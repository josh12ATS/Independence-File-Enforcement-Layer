#!/usr/bin/env python3
"""Deterministic specification-to-code checks for the Independence File.

This is a lightweight static auditor, not an LLM and not a certification tool.
It checks a curated set of high-value requirements and known implementation
boundaries. It never edits project files or changes enforcement behavior.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "spec-audit-results"

def read(rel: str) -> str:
    path = ROOT / rel
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""

def finding(fid: str, severity: str, title: str, spec: str,
            evidence: str, recommendation: str) -> dict:
    return {
        "id": fid, "severity": severity, "title": title,
        "spec_reference": spec, "evidence": evidence,
        "recommendation": recommendation,
    }

def audit() -> list[dict]:
    spec = read("SPEC.md")
    readme = read("README.md")
    demo = read("mi_enforcement/demo.py")
    core = read("mi_enforcement/core.py")
    identity = read("mi_enforcement/identity.py")
    stages = read("mi_enforcement/stages.py")
    findings: list[dict] = []

    if "voice_match" in demo or "voice_match" in identity or "voice_match" in core:
        findings.append(finding(
            "ID-001", "HIGH", "Voice matching appears in verification configuration",
            "§1.5 and §2",
            "The current source contains 'voice_match' in the demo or identity-related code. "
            "The settled spec says voice match is not a standalone verification method; "
            "if used at all, it is only a risk signal.",
            "Remove voice_match from accepted verification methods and demo verification "
            "flows. Keep it, if desired, in a separate risk-signal path that cannot satisfy L2."
        ))

    if 'verify(IdentityLevel.L2_VERIFIED, "device_pin"' in demo:
        findings.append(finding(
            "ID-002", "HIGH", "Demo models L2 verification with a PIN alone",
            "§1.5 and §2",
            'The demo calls verify(IdentityLevel.L2_VERIFIED, "device_pin", ...). '
            "The settled spec requires a PIN or biometric to unlock a device-bound credential "
            "so L2 is genuinely two-factor.",
            "Change the demo to represent both factors and make the verification adapter "
            "require a device-bound credential. Keep the adapter clearly marked as a stub "
            "until real cryptographic verification is integrated."
        ))

    if "def is_unlocked(self, action)" in stages and "return action.stage <= self.current" in stages:
        findings.append(finding(
            "ST-001", "HIGH", "Stage gate checks numeric stage but not the stage action inventory",
            "§0 and §14",
            "StageGate.is_unlocked currently compares action.stage to self.current. "
            "The Stage objects also contain explicit actions sets, but this check does not "
            "verify that the action belongs to the corresponding stage's approved inventory.",
            "Make the stage gate enforce both the numeric stage and membership in that "
            "stage's action set; add tests for a registered action omitted from the stage inventory."
        ))

    if "[OPEN]" in spec and ("Full legal pre-mortem" in spec or "Legal pre-mortem" in spec):
        findings.append(finding(
            "GOV-001", "BLOCKER", "Legal pre-mortem remains open in the specification",
            "§9 and §15",
            "SPEC.md explicitly marks the full legal pre-mortem as [OPEN].",
            "Resolve and document the legal pre-mortem before any pilot launch. This is a "
            "governance dependency, not something a passing unit test can close."
        ))

    if "stubbed" in identity.lower() or "stub" in identity.lower():
        findings.append(finding(
            "ID-003", "BLOCKER", "Identity verification is still a reference stub",
            "§1.5 and §2",
            "The identity module describes verification as stubbed / supplied by the hosting runtime.",
            "Do not treat the reference build as verifying a real person's identity. Before a "
            "pilot, integrate and independently validate the required device-bound two-factor flow."
        ))

    if "_DIRECTIVE_MARKERS" in core or "def tool_content_directs_behavior" in core:
        findings.append(finding(
            "SEC-001", "HIGH", "Prompt-injection detection is a keyword heuristic",
            "§5 and §12",
            "The policy engine uses a fixed marker list to detect directive-like tool content. "
            "The spec itself acknowledges that no complete defense exists.",
            "Retain pre-execution authorization as the decisive control; add layered input "
            "handling and adversarial tests. Never describe this heuristic as comprehensive protection."
        ))

    if "false_alarm_rate" in stages and "confidence interval" not in stages.lower():
        findings.append(finding(
            "MET-001", "MEDIUM", "Stage unlock logic does not evaluate confidence intervals or a recall measure",
            "§13, §14 and §15.6",
            "The stage criteria inspect a false_alarm_rate value and a boolean incidents_caught_at_level. "
            "The spec calls for false-positive rate and recall to be reported with confidence intervals.",
            "Extend the pilot measurement/reporting process to include sample sizes, confidence "
            "intervals, and recall at the designed evidence level before using metrics to unlock stages."
        ))

    if "EmergencyPlan" in read("mi_enforcement/safety.py") and (
        "Build the routing plan" in read("mi_enforcement/safety.py")
        or "build the routing plan" in read("mi_enforcement/safety.py").lower()
    ):
        findings.append(finding(
            "OPS-001", "INFO", "Emergency routing creates a plan; it does not place calls or notify staff",
            "§1.2 and §10",
            "The emergency router builds and returns routing steps. The README also states that "
            "the reference build does not place real calls or contact real people.",
            "Treat this as a design demonstration only. A real deployment needs approved, tested "
            "staff-alerting and 911 handoff integrations, operational ownership, and failure handling."
        ))

    if "not production code" in readme.lower() and (
        "identity verification" in readme.lower()
        and "anomaly detection" in readme.lower()
    ):
        findings.append(finding(
            "SCOPE-001", "INFO", "Repository documents important non-production boundaries",
            "README.md and SPEC.md §12",
            "README.md states that identity verification, anomaly detection, and the agent runtime "
            "are stubs and that the reference build does not perform real-world side effects.",
            "Preserve these warnings in demos and stakeholder materials. Passing tests establish "
            "reference-build behavior only, not production readiness."
        ))

    return findings

def main() -> int:
    OUT.mkdir(exist_ok=True)
    findings = audit()
    counts = {level: sum(x["severity"] == level for x in findings)
              for level in ("BLOCKER", "HIGH", "MEDIUM", "LOW", "INFO")}
    overall = "FINDINGS_RECORDED" if findings else "NO_CURATED_FINDINGS"
    payload = {
        "project": "The Independence File — Enforcement Layer",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": overall,
        "finding_counts": counts,
        "findings": findings,
        "limitations": [
            "This is a deterministic static checklist, not an AI semantic reviewer.",
            "It checks only the curated rules implemented in this script; absence of a finding is not proof of compliance.",
            "Human review, adversarial testing, independent red-teaming, and legal review remain necessary.",
            "The auditor never edits code, changes policy, or deploys the project."
        ],
    }
    lines = [
        "# Independence File — Specification Audit",
        "",
        f"- Generated (UTC): {payload['generated_at']}",
        f"- Overall: **{overall}**",
        f"- Findings: " + ", ".join(f"{k}: {v}" for k, v in counts.items()),
        "",
        "> This is a curated static audit, not a certification or a complete semantic comparison.",
    ]
    for item in findings:
        lines += [
            "",
            f"## [{item['severity']}] {item['id']} — {item['title']}",
            f"- Specification: {item['spec_reference']}",
            f"- Evidence: {item['evidence']}",
            f"- Recommended follow-up: {item['recommendation']}",
        ]
    lines += ["", "## Audit limitations", ""]
    lines += [f"- {x}" for x in payload["limitations"]]
    report = "\n".join(lines) + "\n"
    (OUT / "report.md").write_text(report, encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(report)
    summary_path = __import__("os").environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write(report)
    # Findings are expected audit output, not a workflow execution failure.
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
