# The Independence File — Interactive Demo

The repository includes a browser-based demonstration of the enforcement reference build.

## Run locally

From the repository root:

```bash
python -m mi_enforcement.web_demo
```

Then open [http://localhost:8000](http://localhost:8000).

The demo uses Python's standard library and the OpenAI Responses API. Set `OPENAI_API_KEY` in the hosting provider's private environment settings. Optionally set `OPENAI_MODEL`; the default is `gpt-4o-mini`.

## Publish a shareable browser demo

A Render Blueprint file is included at `render.yaml`.

1. Sign in to Render and choose **New → Blueprint**.
2. Connect your GitHub account and select `josh12ATS/Independence-File-Enforcement-Layer`.
3. Confirm the service settings from `render.yaml` and deploy.
4. Render will provide a public HTTPS URL you can share with your boss.

The repository remains the source of truth. Updates pushed to the configured branch can be redeployed by Render.

## What the demo does

- Provides a browser chat interface.
- Uses an OpenAI model to understand natural language and recent conversation context.
- Produces schema-constrained action proposals from a fixed allowlist.
- Asks follow-up questions when essential details are missing.
- Sends proposals through the actual `PolicyEngine` reference implementation.
- Displays allow, hold, deny, and confirmation outcomes.
- Shows a temporary audit trail for the browser session.

The conversational adapter uses the OpenAI Responses API with Structured Outputs. The model interprets requests and proposes an allowlisted action; the separate `PolicyEngine` remains the decision authority. The model has no tools and cannot perform external actions. If the AI service is unavailable, the chat fails closed and creates no proposal.

## Important limitations

This is a demonstration, not a production service. Stage 3 is preselected to make the guarded high-stakes walkthrough visible. Identity checks and confirmation re-checks are simulated; no PIN is collected or validated. There is no real calendar, bank, device, messaging, staff, or emergency-service connection. No external action is performed. Chat text is sent to OpenAI for model processing; do not enter real personal, financial, medical, or identifying information. API usage may incur charges.

Session state and audit events are held in process memory / temporary files and are not durable or suitable for real client information. Do not enter real personal, financial, medical, or identifying information. The demo is not designed for multiple concurrent production users, authentication, or secure recordkeeping.

For the underlying reference build and its limitations, see the main [README](README.md).
