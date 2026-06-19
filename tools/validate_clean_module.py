#!/usr/bin/env python3

import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from build import Module, clean_module


def make_module(name: str, directory: Path, clean_cmd: list[str]) -> Module:
    return Module(
        name=name,
        language="validation",
        dir=directory,
        build_cmd=[sys.executable, "--version"],
        clean_cmd=clean_cmd,
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="clean-module-") as tmpdir:
        workdir = Path(tmpdir)
        success = make_module(
            "clean-success",
            workdir,
            [sys.executable, "-c", "print('clean ok')"],
        )
        failed = make_module(
            "clean-nonzero",
            workdir,
            [
                sys.executable,
                "-c",
                "import sys; print('clean stdout'); print('clean stderr', file=sys.stderr); sys.exit(7)",
            ],
        )
        missing = make_module(
            "clean-missing-command",
            workdir,
            ["definitely-not-a-real-clean-command"],
        )

        checks = [
            ("successful clean returns True", clean_module(success) is True),
            ("non-zero clean returns False", clean_module(failed) is False),
            ("missing clean command returns False", clean_module(missing) is False),
        ]

    for label, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}: {label}")

    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
