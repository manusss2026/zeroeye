#!/usr/bin/env python3
"""Focused regression checks for tools/openapi_pact.lua safety fixes."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "openapi_pact.lua"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run(command: list[str], *, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=20,
    )


def static_checks(source: str) -> None:
    for name in ("GREEN", "YELLOW", "RED", "CYAN", "RESET"):
        require(f"local {name} =" in source, f"missing local color constant {name}")

    require("local function validate_safe_name" in source, "missing safe-name validator")
    require("local function validate_pact_dir" in source, "missing pact-dir validator")
    require("local function ensure_directory" in source, "missing directory helper")
    require("local function list_json_files" in source, "missing file-listing helper")
    require("return errors == 0" in source, "validator must report failure to caller")
    require("if not validate_pacts() then" in source, "validation mode must exit non-zero")
    require("if not save_pact(pact) then" in source, "generation must fail on write errors")
    require('io.popen("ls ' not in source, "must not shell out to ls")
    require('os.execute("mkdir' not in source, "must not shell out to mkdir")
    require('.. PACT_DIR .. "/*.json' not in source, "must not concatenate pact dir into shell glob")


def runtime_checks(lua: str) -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        env = os.environ.copy()
        env["PACT_DIR"] = temp_dir

        ok = run([lua, str(SCRIPT), "--consumer", "web-app"], env=env)
        require(ok.returncode == 0, f"valid consumer failed:\n{ok.stdout}\n{ok.stderr}")
        require(
            (Path(temp_dir) / "web-app-tent-of-trials-api.json").exists(),
            "expected pact file was not generated",
        )

        for consumer in ("../bad", "a/b", "name;rm", "..", "name$HOME"):
            bad = run([lua, str(SCRIPT), "--consumer", consumer], env=env)
            require(bad.returncode != 0, f"unsafe consumer accepted: {consumer}")

        invalid_dir = Path(temp_dir) / "invalid"
        invalid_dir.mkdir()
        (invalid_dir / "broken.json").write_text("{not-json", encoding="utf-8")
        bad_env = env.copy()
        bad_env["PACT_DIR"] = str(invalid_dir)
        invalid = run([lua, str(SCRIPT), "--validate"], env=bad_env)
        require(invalid.returncode != 0, "invalid pact validation exited successfully")


def luac_check(luac: str) -> None:
    result = run([luac, "-p", str(SCRIPT)], env=os.environ.copy())
    require(result.returncode == 0, f"luac parse check failed:\n{result.stdout}\n{result.stderr}")


def main() -> int:
    source = SCRIPT.read_text(encoding="utf-8")
    static_checks(source)

    lua = shutil.which("lua")
    if lua:
        runtime_checks(lua)
        print("runtime lua checks passed")
    else:
        print("lua not found; runtime checks skipped")

    luac = shutil.which("luac")
    if luac:
        luac_check(luac)
        print("luac parse check passed")
    else:
        print("luac not found; parse check skipped")

    print("openapi_pact safety checks passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssertionError as error:
        print(f"validation failed: {error}", file=sys.stderr)
        raise SystemExit(1)
