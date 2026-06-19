#!/usr/bin/env python3

import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OPENAPI_DIFF = ROOT / "tools" / "openapi_diff.lua"


def assert_true(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=15,
    )


def resolve_executable(env_name: str, fallback: str) -> str | None:
    configured = os.environ.get(env_name)
    if configured:
        return configured if Path(configured).exists() else shutil.which(configured)
    return shutil.which(fallback)


def write_spec(path: Path, paths: list[str]) -> None:
    path.write_text(
        "openapi: 3.0.0\n"
        "info:\n"
        "  title: Sample API\n"
        "  version: 1.0.0\n"
        "paths:\n"
        + "".join(
            textwrap.dedent(
                f"""\
                  {api_path}:
                    get:
                      operationId: {api_path.strip('/').replace('/', '_') or 'root'}Get
                """
            )
            for api_path in paths
        ),
        encoding="utf-8",
    )


def validate_static_regressions() -> None:
    source = OPENAPI_DIFF.read_text(encoding="utf-8")
    assert_true("RED .." not in source, "undefined RED color alias is still used")
    assert_true("YELLOW .." not in source, "undefined YELLOW color alias is still used")
    assert_true(".. RESET" not in source, "undefined RESET color alias is still used")
    assert_true("#content:gmatch" not in source, "line count still treats gmatch as a table")
    assert_true("local function count_lines" in source, "safe line counting helper is missing")


def validate_runtime(lua_bin: str) -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        left = temp / "left.yaml"
        right = temp / "right.yaml"
        write_spec(left, ["/orders"])
        write_spec(right, ["/orders", "/accounts"])

        self_diff = run_command([lua_bin, str(OPENAPI_DIFF), "--self", str(left)])
        assert_true(self_diff.returncode == 0, self_diff.stderr or self_diff.stdout)
        assert_true("consistent with itself" in self_diff.stdout, "self diff did not complete")

        missing = run_command([lua_bin, str(OPENAPI_DIFF), "--self", str(temp / "missing.yaml")])
        assert_true(missing.returncode != 0, "missing input should fail")
        combined_missing = missing.stdout + missing.stderr
        assert_true("Cannot open file" in combined_missing, "missing-file error is not readable")
        assert_true("attempt to" not in combined_missing, "missing-file path crashed with Lua traceback")

        changed = run_command([lua_bin, str(OPENAPI_DIFF), "--left", str(left), "--right", str(right)])
        assert_true(changed.returncode == 0, changed.stderr or changed.stdout)
        assert_true("Added endpoints:" in changed.stdout, "left/right diff summary missing")
        assert_true("+ /accounts" in changed.stdout, "added endpoint was not reported")


def main() -> int:
    validate_static_regressions()

    lua_bin = resolve_executable("LUA_BIN", "lua")
    if lua_bin is None:
        print("Static checks passed; Lua runtime not found, so runtime scenarios were skipped.")
        return 0

    luac_bin = resolve_executable("LUAC_BIN", "luac")
    if luac_bin is not None:
        syntax = run_command([luac_bin, "-p", str(OPENAPI_DIFF)])
        assert_true(syntax.returncode == 0, syntax.stderr or syntax.stdout)
    else:
        print("luac not found; syntax validation skipped.")

    validate_runtime(lua_bin)
    print("openapi_diff validation passed.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
