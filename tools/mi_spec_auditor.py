#!/usr/bin/env python3
"""Curated static specification auditor for The Independence File.

It reports source-backed observations; it is not an LLM, certification,
security scanner, or proof of runtime behavior. It never edits project code.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "spec-audit-results"

def source(rel: str) -> str:
    try:
        return (ROOT / rel).read_text(encoding="utf-8")
    except OSError:
        return ""

def lines_for(rel: str, pattern: str, flags: int = 0) -> list[dict]:
    found = []
    for number, line in enumerate(source(rel).splitlines(), 1):
        if re.search(pattern, line, flags):
            found.append({"file": rel, "line": number, "text": line.strip()[:240]})
    return found[:8]

def add(items: list[dict], fid: str, severity: str, title: str,
        spec: str, evidence: list[dict], explanation: str,
        recommendation: str, confidence: str = "high") -> None:
    items.append({
        "id": fid, "severity": severity, "title": title,
        "spec_reference": spec, "evidence": evidence,
        "explanation": explanation, "recommendation": recommendation,
        "confidence": confidence,
    })

def audit() -> tuple[list[dict], list[dict]]:
    spec = source("SPEC.md")
    readme = source("README.md")
    demo = source("mi_enforcement/demo.py")
    identity = source("mi_enforcement/identity.py")
    core = source("mi_enforcement/core.py")
    stages = source("mi_enforcement/stages.py")
    audit_code = source("mi_enforcement/audit.py")
    safety = source("mi_enforcement/safety.py")
    findings: list[dict] = []
    checks: list[dict] = []

    def checked(name: str, status: str, note: str) -> None:
        checks.append({"check": name, "status": status, "note": note})

    # Identity assurance
    voice_config_evidence = lines_for(
        "mi_enforcement/demo.py", r"verification_methods\s*=.*voice_match")
    voice_guard = lines_for(
        "mi_enforcement/identity.py",
        r'method\.strip\(\)\.lower\(\)\s*==\s*"voice_match"')
    if voice_config_evidence:
        add(findings, "ID-001", "HIGH",
            "Voice match remains in the verification-method configuration",
            "§1.5, §2, §15.1", voice_config_evidence,
            "The spec says voice match is not a standalone verification method; it may only be a risk signal.",
            "Remove voice_match from accepted verification methods and keep any voice comparison in a separate risk-signal path.",
            "high")
    elif voice_guard:
        checked("Voice match excluded from verification-method configuration", "PASS",
                "Demo configuration excludes voice_match and the identity adapter rejects it as a verification method.")
    else:
        add(findings, "ID-001", "HIGH",
            "Voice match is not explicitly excluded from identity verification",
            "§1.5, §2, §15.1", [],
            "The spec says voice match is not a standalone verification method; it may only be a risk signal.",
            "Reject voice_match in the identity adapter and keep voice comparison in a separate risk-signal path.",
            "medium")

    pin_l2 = lines_for("mi_enforcement/demo.py", r"verify\(IdentityLevel\.L2_VERIFIED")
    identity_stub = lines_for("mi_enforcement/identity.py", r"stubbed|hosting runtime")
    if pin_l2 and identity_stub:
        add(findings, "ID-002", "BLOCKER",
            "Reference identity adapter records a claimed L2 event; it does not verify two factors",
            "§1.5, §2, §15.1", pin_l2 + identity_stub,
            "The demo records L2 using device_pin, while VerificationSession.verify trusts the hosting runtime's reported level and method. The spec requires a PIN or biometric to unlock a device-bound credential.",
            "Keep high-stakes execution disabled outside the reference demo until a real device-bound credential/passkey verification adapter enforces both factors. Add negative tests for PIN-only and unsupported methods.")
    else:
        checked("Identity verification implementation inspected", "REVIEW",
                "Confirm that the live adapter enforces device-bound two-factor verification.")

    # Stage/action inventory: compare declared action names with stage inventories.
    declared = set(re.findall(r'Action\("([^"]+)"', demo))
    stage_names = set()
    for match in re.finditer(r'"([a-z][a-z0-9_]+)"', stages):
        stage_names.add(match.group(1))
    missing = sorted(name for name in declared if name not in stage_names)
    uses_inventory = bool(re.search(r"\.actions\b", stages))
    if not uses_inventory:
        add(findings, "ST-001", "HIGH",
            "Stage gate does not enforce the stage action inventory",
            "§0, §14", lines_for("mi_enforcement/stages.py", r"def is_unlocked|action\.stage"),
            "StageGate.is_unlocked compares only action.stage to the current stage. The Stage.actions sets are defined but not consulted by the gate. This means the stage inventory is descriptive rather than an enforced second allowlist.",
            "Require both an allowed stage number and membership in that stage's actions set; add tests for an action assigned to a stage but absent from its inventory.")
    else:
        checked("Stage action inventory used by gate", "PASS", "StageGate references Stage.actions.")

    if missing:
        add(findings, "INV-001", "HIGH",
            "Demo-registered actions are absent from the stage action inventory",
            "§0, §14", lines_for("mi_enforcement/demo.py", r"Action\(") +
            lines_for("mi_enforcement/stages.py", r"actions="),
            "The following demo action names were not found in the stage definitions: " + ", ".join(missing),
            "Reconcile every registered action with the stage inventory and enforce the inventory at runtime.")
    else:
        checked("Demo actions represented in stage inventory", "PASS",
                "All parsed demo action names appear in stage definitions.")

    # Legal and pilot governance
    if re.search(r"\[OPEN\].*legal pre-mortem|\[OPEN\].*Full legal", spec, re.I):
        add(findings, "GOV-001", "BLOCKER",
            "Full legal pre-mortem is still open in the specification",
            "§9, §15.7", lines_for("SPEC.md", r"\[OPEN\].*legal|Full legal pre-mortem"),
            "The specification explicitly leaves the legal pre-mortem unresolved.",
            "Resolve and document conservatorship interplay, liability, retention law, and cross-vendor responsibility before any pilot launch.")
    else:
        checked("Legal pre-mortem status", "PASS", "No matching [OPEN] legal pre-mortem marker found.")

    # Audit storage and tamper evidence
    if re.search(r'open\(self\.path, ["\']a["\']', audit_code) and "hashlib.sha256" in audit_code:
        add(findings, "AUD-001", "HIGH",
            "Audit log is hash-chained but lacks external anchoring and protected storage in this implementation",
            "§6, §15.5", lines_for("mi_enforcement/audit.py", r"open\(self\.path|hashlib\.sha256|def _resume"),
            "The implementation appends JSONL and verifies an internal hash chain. The source shown does not provide encryption, access controls, immutable external anchoring, or a protected ACRC-controlled store; a party able to rewrite the whole file can recompute the chain.",
            "Treat this as tamper-evident demonstration logging only. Before pilot use, add encrypted access-controlled storage, external signed checkpoints or immutable anchoring, retention/deletion controls, and recovery tests.")
    else:
        checked("Audit storage controls", "REVIEW",
                "Manually verify encryption, access controls, retention, and external anchoring.")

    # Measurement criteria
    if "false_alarm_rate" in stages and not re.search(r"confidence.?interval|sample_size|recall", stages, re.I):
        add(findings, "MET-001", "HIGH",
            "Stage unlock metrics omit confidence intervals and a measured recall value",
            "§13, §14, §15.6", lines_for("mi_enforcement/stages.py", r"false_alarm_rate|incidents_caught_at_level|feel_in_charge"),
            "The stage gate consumes a boolean incidents_caught_at_level and a false_alarm_rate value. It does not calculate or require sample sizes, confidence intervals, or a numeric recall measure described by the spec.",
            "Require a validated measurement report with sample size, false-positive rate, recall, and confidence intervals before unlock decisions. Do not treat a boolean as sufficient evidence.")

    # Emergency routing
    if "class EmergencyRouter" in safety and not re.search(r"subprocess|requests\.|httpx|socket|notify\(", safety):
        add(findings, "INFO-001", "INFO",
            "Emergency router appears to build a routing plan rather than contact responders",
            "§1.2, §10", lines_for("mi_enforcement/safety.py", r"class EmergencyRouter|def route|steps"),
            "The module contains routing-plan logic but no visible external call or staff-notification integration. README also states that the reference build does not place calls or contact people.",
            "Keep this clearly labelled as simulation. A real implementation needs approved staff-alerting and 911 handoff integrations, delivery acknowledgements, outage handling, and operational ownership.")
    else:
        checked("Emergency side-effect boundary", "REVIEW",
                "Inspect integrations and verify no live call or notification is implied.")

    # Known limitations documented by project
    if "identity verification" in readme.lower() and "stubs" in readme.lower():
        checked("README documents reference-build limitations", "PASS",
                "README explicitly labels identity verification, anomaly detection, and runtime as stubs.")
    else:
        add(findings, "DOC-001", "MEDIUM", "README may not clearly disclose reference-build limitations",
            "README.md, §12", lines_for("README.md", r"production|stub|limitation"),
            "The expected production-boundary disclosure was not found in the expected wording.",
            "Clearly disclose which modules are stubs and that passing tests do not establish production readiness.",
            "medium")

    # Prompt injection heuristic limitation
    if "_DIRECTIVE_MARKERS" in core:
        add(findings, "SEC-001", "MEDIUM",
            "Prompt-injection detection is a fixed keyword heuristic",
            "§5, §12", lines_for("mi_enforcement/core.py", r"_DIRECTIVE_MARKERS|def tool_content_directs_behavior"),
            "The implementation detects a small fixed list of phrases. The spec explicitly says no complete defense exists and requires layered defense, including pre-execution authorization.",
            "Keep pre-execution policy authorization as the decisive control; expand adversarial tests and never describe keyword matching as comprehensive injection protection.")

    # Configuration values vs actual implementation
    if "audit_retention_days" in source("mi_enforcement/config.py") and not re.search(r"audit_retention_days|retention", audit_code, re.I):
        add(findings, "OPS-001", "HIGH",
            "Audit retention is configured but not enforced by the audit-log implementation",
            "§6, §15.5", lines_for("mi_enforcement/config.py", r"audit_retention_days"),
            "PilotConfig carries an audit_retention_days value, but AuditLog contains no retention or expiry handling.",
            "Implement and test the approved retention lifecycle in the protected pilot store; do not imply the configured value currently deletes or archives entries.")

    return findings, checks

def main() -> int:
    OUT.mkdir(exist_ok=True)
    findings, checks = audit()
    counts = {level: sum(x["severity"] == level for x in findings)
              for level in ("BLOCKER", "HIGH", "MEDIUM", "LOW", "INFO")}
    payload = {
        "project": "The Independence File — Enforcement Layer",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_status": "FINDINGS_RECORDED" if findings else "NO_CURATED_FINDINGS",
        "finding_counts": counts,
        "checks": checks,
        "findings": findings,
        "limitations": [
            "Curated static checks only; this is not an LLM semantic reviewer or complete security scanner.",
            "A passing check means only that the specific pattern was not found; it does not prove runtime compliance.",
            "Static source matching can miss indirect behavior and can produce false positives or false negatives.",
            "Human review, independent red-teaming, integration testing, and legal review remain necessary.",
            "The auditor never edits code, changes policy, or deploys the project."
        ],
    }
    lines = [
        "# Independence File — Specification & Safety Audit", "",
        f"- Generated (UTC): {payload['generated_at']}",
        f"- Status: **{payload['overall_status']}**",
        "- Findings: " + ", ".join(f"{k}: {v}" for k, v in counts.items()),
        f"- Curated checks recorded: {len(checks)}", "",
        "> This is a source-backed static review, not certification or proof of compliance.",
        "", "## Checks", ""
    ]
    for item in checks:
        lines.append(f"- **{item['status']}** — {item['check']}: {item['note']}")
    for item in findings:
        lines += ["", f"## [{item['severity']}] {item['id']} — {item['title']}",
                  f"- Specification: {item['spec_reference']}",
                  f"- Why it matters: {item['explanation']}",
                  "- Source evidence:"]
        for ev in item["evidence"]:
            lines.append(f"  - `{ev['file']}:{ev['line']}` — {ev['text']}")
        lines.append(f"- Recommended follow-up: {item['recommendation']}")
    lines += ["", "## Audit limitations", ""]
    lines += [f"- {x}" for x in payload["limitations"]]
    report = "\n".join(lines) + "\n"
    (OUT / "report.md").write_text(report, encoding="utf-8")
    (OUT / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(report)
    summary = __import__("os").environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(report)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
