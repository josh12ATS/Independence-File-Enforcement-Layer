#!/usr/bin/env python3
"""Run the MI Enforcement Layer demo and unittest battery, then report results.

This runner intentionally executes only the two reviewed project commands.
It does not modify enforcement rules, permissions, configuration, or source files.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "qa-agent-results"
TIMEOUT_SECONDS = int(os.environ.get("MI_QA_TIMEOUT_SECONDS", "180"))

CHECKS = [
    ("Demo walkthrough", [sys.executable, "-m", "mi_enforcement.demo"]),
    ("Unit test battery", [
        sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"
    ]),
]


def run_check(name: str, command: list[str]) -> dict:
    print(f"\n{'=' * 72}\n{name}\n$ {' '.join(command)}\n{'=' * 72}", flush=True)
    started = datetime.now(timezone.utc)
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
        output = completed.stdout or ""
        return_code = completed.returncode
        status = "PASS" if return_code == 0 else "FAIL"
        error = None
    except subprocess.TimeoutExpired as exc:
        raw = exc.stdout or ""
        output = raw.decode(errors="replace") if isinstance(raw, bytes) else raw
        return_code = None
        status = "TIMEOUT"
        error = f"Command exceeded {TIMEOUT_SECONDS} seconds."
    except OSError as exc:
        output = ""
        return_code = None
        status = "ERROR"
        error = f"Could not start command: {exc}"

    ended = datetime.now(timezone.utc)
    print(output, end="" if output.endswith("\n") or not output else "\n", flush=True)
    print(f"\n[{status}] {name}", flush=True)
    return {
        "name": name,
        "command": command,
        "status": status,
        "return_code": return_code,
        "started_at": started.isoformat(),
        "finished_at": ended.isoformat(),
        "duration_seconds": round((ended - started).total_seconds(), 3),
        "error": error,
        "output": output,
    }


def make_markdown(results: list[dict]) -> str:
    passed = sum(r["status"] == "PASS" for r in results)
    lines = [
        "# MI Enforcement Layer — QA Agent Report",
        "",
        f"- Run time (UTC): {datetime.now(timezone.utc).isoformat()}",
        f"- Overall: **{'PASS' if passed == len(results) else 'ATTENTION REQUIRED'}**",
        f"- Checks passed: {passed}/{len(results)}",
        "",
        "| Check | Result | Duration | Exit code |",
        "|---|---:|---:|---:|",
    ]
    for result in results:
        lines.append(
            f"| {result['name']} | **{result['status']}** | "
            f"{result['duration_seconds']}s | "
            f"{result['return_code'] if result['return_code'] is not None else '—'} |"
        )
    lines += ["", "## Findings"]
    for result in results:
        lines += ["", f"### {result['name']}: {result['status']}"]
        if result["error"]:
            lines.append(f"- {result['error']}")
        if result["status"] != "PASS":
            lines.append("- Review the captured command output below to locate the failure.")
        if result["name"] == "Unit test battery":
            import re
            match = re.search(r"Ran\s+(\d+)\s+tests?", result["output"])
            if match:
                lines.append(f"- unittest reported {match.group(1)} test(s).")
            if "FAILED (" in result["output"]:
                lines.append("- unittest reported one or more failing tests.")
            elif "OK" in result["output"] and result["status"] == "PASS":
                lines.append("- unittest reported OK.")
        lines += ["", "<details>", "<summary>Full command output</summary>", "", "```text"]
        lines.append(result["output"].rstrip() or "(no output)")
        lines += ["```", "</details>"]
    lines += [
        "",
        "## Scope and safety",
        "",
        "This agent runs only the repository demo and unittest discovery commands. "
        "It does not auto-fix code, alter policy settings, or deploy the project. "
        "A passing test run is not a certification of production safety.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    RESULTS_DIR.mkdir(exist_ok=True)
    results = [run_check(name, command) for name, command in CHECKS]
    report = make_markdown(results)
    payload = {
        "project": "MI Enforcement Layer",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "PASS" if all(r["status"] == "PASS" for r in results)
                          else "ATTENTION_REQUIRED",
        "checks": results,
    }
    # Keep raw outputs in JSON and a human-readable report for local review/CI.
    (RESULTS_DIR / "report.md").write_text(report, encoding="utf-8")
    (RESULTS_DIR / "results.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    print("\n" + report, flush=True)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(report)

    return 0 if payload["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
