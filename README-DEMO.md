# The Independence File — Interactive Demo

The repository includes a browser-based demonstration of the enforcement reference build.

## Run locally

From the repository root:

```bash
python -m mi_enforcement.web_demo
```

Then open [http://localhost:8000](http://localhost:8000).

The demo uses only the Python standard library. It does not require an API key or external service.

## Publish a shareable browser demo

A Render Blueprint file is included at `render.yaml`.

1. Sign in to Render and choose **New → Blueprint**.
2. Connect your GitHub account and select `josh12ATS/Independence-File-Enforcement-Layer`.
3. Confirm the service settings from `render.yaml` and deploy.
4. Render will provide a public HTTPS URL you can share with your boss.

The repository remains the source of truth. Updates pushed to the configured branch can be redeployed by Render.

## What the demo does

- Provides a browser chat interface.
- Converts a small set of natural-language requests into structured action proposals.
- Sends proposals through the actual `PolicyEngine` reference implementation.
- Displays allow, hold, deny, and confirmation outcomes.
- Shows a temporary audit trail for the browser session.

The intent adapter is deterministic and is **not a live AI model**. It is deliberately small and transparent so the walkthrough can be used without API keys or external dependencies. It can later be replaced by an AI agent adapter while keeping the enforcement engine as the decision authority.

## Important limitations

This is a demonstration, not a production service. Stage 3 is preselected to make the guarded high-stakes walkthrough visible. Identity checks and confirmation re-checks are simulated; no PIN is collected or validated. There is no real calendar, bank, device, messaging, staff, or emergency-service connection. No external action is performed.

Session state and audit events are held in process memory / temporary files and are not durable or suitable for real client information. Do not enter real personal, financial, medical, or identifying information. The demo is not designed for multiple concurrent production users, authentication, or secure recordkeeping.

For the underlying reference build and its limitations, see the main [README](README.md).
