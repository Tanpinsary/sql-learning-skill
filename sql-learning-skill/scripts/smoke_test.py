#!/usr/bin/env python3
"""Smoke tests for the sql-learning-skill MVP."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
GRADER = ROOT / "scripts" / "grade_submission.py"
MANIFEST = ROOT / "examples" / "beginner_joins_manifest.json"
ANSWERS = ROOT / "examples" / "beginner_joins_answers.json"
MYSQL_MANIFEST = ROOT / "examples" / "mysql_simple_manifest.json"
MYSQL_ANSWERS = ROOT / "examples" / "mysql_simple_answers.json"


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="sql-learning-skill-") as temp_dir:
        env = os.environ.copy()
        env["SQL_LEARNING_SKILL_DATA_DIR"] = temp_dir
        run([sys.executable, str(GRADER), "--manifest", str(MANIFEST), "--validate-only"], env)
        result = run(
            [
                sys.executable,
                str(GRADER),
                "--manifest",
                str(MANIFEST),
                "--answers",
                str(ANSWERS),
                "--format",
                "json",
            ],
            env,
        )
        report = json.loads(result.stdout)
        assert report["earned_points"] == report["total_points"], report
        run([sys.executable, str(GRADER), "--manifest", str(MYSQL_MANIFEST), "--validate-only"], env)
        mysql_result = run(
            [
                sys.executable,
                str(GRADER),
                "--manifest",
                str(MYSQL_MANIFEST),
                "--answers",
                str(MYSQL_ANSWERS),
                "--format",
                "json",
            ],
            env,
        )
        mysql_report = json.loads(mysql_result.stdout)
        assert mysql_report["dialect"] == "mysql", mysql_report
        assert mysql_report["earned_points"] == mysql_report["total_points"], mysql_report
        data_dir = Path(temp_dir)
        assert (data_dir / "sessions.jsonl").exists(), "sessions.jsonl was not written"
        assert (data_dir / "last_report.json").exists(), "last_report.json was not written"
        assert (data_dir / "last_report.md").exists(), "last_report.md was not written"
        wrong_answers = data_dir / "wrong_answers.jsonl"
        assert not wrong_answers.exists() or wrong_answers.read_text(encoding="utf-8") == ""
    print("sql-learning-skill smoke test passed")
    return 0


def run(command: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"command failed with exit {result.returncode}: {' '.join(command)}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
