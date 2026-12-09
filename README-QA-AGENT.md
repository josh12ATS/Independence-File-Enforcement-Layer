# MI Enforcement QA Agent

This small QA runner executes the two project checks requested:

1. `python -m mi_enforcement.demo`
2. `python -m unittest discover -s tests -v`

It captures the full output, records each command's exit code and runtime, and writes:

- `qa-agent-results/report.md` — readable pass/fail report
- `qa-agent-results/results.json` — machine-readable report and raw command output

## Run locally

From the repository root:

```bash
python tools/mi_qa_agent.py
```

The script uses the active Python interpreter (`sys.executable`) and has no third-party
dependencies. By default, each command has a 180-second timeout. To change it:

```bash
MI_QA_TIMEOUT_SECONDS=300 python tools/mi_qa_agent.py
```

A non-zero exit code means at least one check failed, timed out, or could not start.

## Run automatically on GitHub

Copy `.github/workflows/mi-enforcement-qa.yml` into the repository's
`.github/workflows/` directory. GitHub Actions will run the agent on pushes,
pull requests, and manual workflow dispatch. The report is added to the Actions
run summary and uploaded as an artifact.

run3
The demo successfully walked through all 10 scenarios, including financial safeguards, supporter permissions, emergency routing, and staged unlocking.
## Safety boundary

The agent runs only the two fixed commands above. It does not accept arbitrary
shell commands, install dependencies, edit source files, auto-fix failures, or
deploy the project. A passing run is useful evidence that the demo and current
tests execute successfully; it is not a production-safety certification.
