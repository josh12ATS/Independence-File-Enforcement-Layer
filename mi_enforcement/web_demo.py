"""Browser demo for The Independence File enforcement reference build.

Run with: python -m mi_enforcement.web_demo
This is a single-process, in-memory demonstration. It performs no external actions.
"""
from __future__ import annotations

import json
import os
import tempfile
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .audit import AuditLog
from .config import PilotConfig
from .core import (
    Action, ActionProposal, ActionRegistry, Clarity, DecisionKind,
    IdentityLevel, PolicyEngine, RiskTier,
)
from .identity import VerificationSession
from .permissions import PermissionStore
from .safety import AnomalyDetector
from .scenario_simulator import evaluate_profile_scenario
from .stages import StageGate
from .ai_adapter import interpret_with_ai

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
SESSIONS: dict[str, dict] = {}


def new_session() -> dict:
    """Create an isolated, temporary policy engine for one demo browser."""
    fd, log_path = tempfile.mkstemp(prefix="independence-demo-", suffix=".jsonl")
    os.close(fd)
    config = PilotConfig(
        verification_methods=["device_pin"],
        emergency_911_mode="staff_mediated",
        staff_notification_amount_threshold=200.0,
        known_payees=["GreenGrocer", "Landlord", "Pharmacy"],
        typical_amount_baseline=50.0,
        false_alarm_bound=0.05,
        audit_retention_days=365,
        audit_storage="temporary-demo-log",
        red_team_owner="demo-only",
        red_team_cadence="quarterly",
        staff_on_call_contact="demo-placeholder",
    )
    audit = AuditLog(log_path)
    registry = ActionRegistry()
    for action in [
        Action("read_calendar", RiskTier.ROUTINE, "read your calendar", stage=1),
        Action("explain_document", RiskTier.ROUTINE, "explain a document", stage=1),
        Action("draft_message", RiskTier.ROUTINE, "draft a message", stage=1),
        Action("read_money_activity", RiskTier.ROUTINE, "look at money activity", stage=2),
        Action("send_money", RiskTier.HIGH_STAKES, "send money", stage=3),
        Action("share_private_info", RiskTier.HIGH_STAKES, "share private information", stage=3),
        Action("contact_third_party", RiskTier.HIGH_STAKES, "contact someone else", stage=3),
    ]:
        registry.register(action)
    identity = VerificationSession(audit)
    # Demo-only simulated session identity. No PIN is collected or checked.
    identity.verify(IdentityLevel.L1_DEVICE, "demo_session", "person")
    permissions = PermissionStore(audit, config)
    safety = AnomalyDetector(config)
    stages = StageGate(audit, config)
    # Stage 3 is shown as an already-earned pilot state for the walkthrough.
    stages.current = 3
    engine = PolicyEngine(config, registry, identity, permissions, audit, safety, stages)
    return {
        "engine": engine, "audit": audit, "log_path": log_path,
        "pending": None, "messages": [], "profile": "idd", "scenario_report": None, "created": True,
    }


def decision_payload(decision) -> dict:
    return {
        "kind": decision.kind.value,
        "message": decision.plain_words,
        "requires_confirmation": bool(decision.confirmation_token),
        "token": decision.confirmation_token,
        "audit_category": decision.audit_category,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "IndependenceDemo/1.0"

    def log_message(self, fmt, *args):
        # Avoid logging user-entered chat text to the hosting console.
        super().log_message(fmt, *args)

    def _json(self, status: int, payload: dict, sid: str | None = None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if sid:
            self.send_header("Set-Cookie", f"demo_session={sid}; HttpOnly; SameSite=Lax; Path=/")
        self.end_headers()
        self.wfile.write(body)

    def _session(self) -> tuple[str, dict]:
        cookie = self.headers.get("Cookie", "")
        sid = next((part.split("=", 1)[1] for part in cookie.split("; ")
                    if part.startswith("demo_session=")), None)
        if not sid or sid not in SESSIONS:
            sid = uuid.uuid4().hex
            SESSIONS[sid] = new_session()
        return sid, SESSIONS[sid]

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/fresh":
            # Share this route to give each visitor a brand-new, isolated demo session.
            sid = uuid.uuid4().hex
            SESSIONS[sid] = new_session()
            self.send_response(303)
            self.send_header("Location", "/")
            self.send_header("Set-Cookie", f"demo_session={sid}; HttpOnly; SameSite=Lax; Path=/")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        if path == "/health":
            return self._json(200, {"ok": True, "mode": "demo"})
        if path == "/api/state":
            sid, session = self._session()
            return self._json(200, {
                "messages": session["messages"],
                "audit": self._audit_rows(session),
                "stage": session["engine"].stages.current,
                "profile": session["profile"],
                "scenario_report": session["scenario_report"],
                "mode": "SIMULATED DEMO",
            }, sid)
        if path in ("/", "/index.html"):
            page = (WEB_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page)
            return
        self._json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        sid, session = self._session()
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 8000:
                return self._json(413, {"error": "Message too large"}, sid)
            data = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"error": "Invalid request"}, sid)

        if path == "/api/profile":
            profile = str(data.get("profile", "idd")).strip().lower()
            if profile not in {"idd", "dementia", "tbi"}:
                return self._json(400, {"error": "Choose IDD, dementia, or TBI."}, sid)
            session["profile"] = profile
            session["scenario_report"] = None
            return self._json(200, {
                "ok": True, "profile": profile, "scenario_report": None,
            }, sid)

        if path == "/api/evaluate":
            scenario = str(data.get("scenario", ""))[:4000].strip()
            if not scenario:
                return self._json(400, {"error": "Describe a scenario first."}, sid)
            report = evaluate_profile_scenario(
                session["profile"], scenario, session["engine"].config
            )
            session["scenario_report"] = report
            return self._json(200, {
                "profile": session["profile"], "scenario_report": report,
            }, sid)

        if path == "/api/chat":
            message = str(data.get("message", ""))[:2000].strip()
            actor = "supporter" if data.get("actor") == "supporter" or message.lower().startswith("i am a supporter") or message.lower().startswith("i'm a supporter") or message.lower().startswith("as a supporter") else "person"
            if not message:
                return self._json(400, {"error": "Type a message first."}, sid)
            session["messages"].append({"role": "user", "text": message})
            try:
                intro, proposal = interpret_with_ai(message, actor, session["messages"])
                if proposal is None:
                    result = {"kind": "info", "message": intro, "requires_confirmation": False}
                else:
                    decision = session["engine"].propose(proposal)
                    result = decision_payload(decision)
                    result["message"] = intro + "\n\nEnforcement decision: " + result["message"]
                    session["pending"] = result.get("token")
            except Exception as exc:
                # Fail closed: an unavailable AI must never fall back to an
                # unreviewed action or silently claim the request was handled.
                result = {
                    "kind": "locked",
                    "message": f"I couldn't reach the conversational AI just now, so I did not create or submit an action. {exc}",
                    "requires_confirmation": False,
                }
            session["messages"].append({"role": "agent", "text": result["message"], "decision": result["kind"]})
            return self._json(200, {
                "reply": result, "audit": self._audit_rows(session),
                "messages": session["messages"],
            }, sid)

        if path == "/api/confirm":
            token = session.get("pending")
            if not token:
                return self._json(409, {"error": "There is no pending confirmation."}, sid)
            # This is explicitly simulated. No PIN is collected or validated.
            session["engine"].identity.verify(IdentityLevel.L2_VERIFIED, "demo_simulated_recheck", "person")
            decision = session["engine"].confirm(token, hold_acknowledged=True)
            result = decision_payload(decision)
            session["pending"] = None
            session["messages"].append({"role": "agent", "text": "SIMULATED RE-CHECK: " + result["message"], "decision": result["kind"]})
            return self._json(200, {"reply": result, "audit": self._audit_rows(session), "messages": session["messages"]}, sid)

        if path == "/api/reset":
            old = session.get("log_path")
            if old and os.path.exists(old):
                os.unlink(old)
            SESSIONS[sid] = new_session()
            return self._json(200, {"ok": True, "messages": [], "audit": [], "profile": "idd", "scenario_report": None}, sid)
        return self._json(404, {"error": "Not found"}, sid)

    @staticmethod
    def _audit_rows(session: dict) -> list[dict]:
        return [
            {"seq": row["seq"], "time": row["ts"][11:19], "category": row["category"],
             "actor": row["actor"], "summary": row["summary"], "hash": row["hash"][:12]}
            for row in session["audit"].entries()[-30:]
        ]


def main():
    port = int(os.environ.get("PORT", "8000"))
    host = os.environ.get("HOST", "0.0.0.0")
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"Independence File demo listening on {host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
