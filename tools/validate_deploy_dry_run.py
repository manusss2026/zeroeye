#!/usr/bin/env python3
"""Validate deployment dry-run output without touching remote systems."""

from __future__ import annotations

import contextlib
import io
import os

import deploy


def main() -> int:
    os.environ["REGISTRY_TOKEN"] = "super-secret-token"
    plan = deploy.build_dry_run_plan(["backend"], "staging", "test-123")
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        deploy.print_dry_run_plan(plan, "staging", "deployment")
    rendered = output.getvalue()

    required = [
        "cargo build --release",
        "cargo test --release",
        "docker build",
        "docker push",
        "kubectl apply",
        "kubectl set image",
        "kubectl scale",
        "kubectl rollout status",
        "curl",
        "deploy/k8s/backend.yaml",
        "staging-cluster/tent-staging",
        "REGISTRY_TOKEN=***REDACTED***",
        "DRY-RUN SUMMARY: 11 actions would have run",
    ]
    missing = [text for text in required if text not in rendered]
    if missing:
        raise AssertionError(f"dry-run output missing: {missing}")
    if "super-secret-token" in rendered:
        raise AssertionError("dry-run output leaked a secret environment value")

    rollback = deploy.build_dry_run_plan(["backend"], "production", "ignored", rollback_version="v1.2.3")
    rollback_output = io.StringIO()
    with contextlib.redirect_stdout(rollback_output):
        deploy.print_dry_run_plan(rollback, "production", "rollback")
    rollback_rendered = rollback_output.getvalue()
    if "cargo build --release" in rollback_rendered:
        raise AssertionError("rollback dry-run should not include a build action")
    if "v1.2.3" not in rollback_rendered:
        raise AssertionError("rollback dry-run did not include the requested version")

    print("deploy dry-run validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
