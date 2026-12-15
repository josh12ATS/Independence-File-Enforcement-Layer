# The Independence File — Enforcement Layer (Reference Implementation)

**Status:** working reference build, updated 2026-12-07. Supplementary to the enforcement spec (`SPEC.md` in this repo). The December 7, 2026 decisions are settled and reflected in the demo configuration: 365-day audit retention, $200 staff-notification threshold, quarterly red teaming by independent reviewers, 5% false-alarm bound, three stages.

**What this is:** executable code for the enforcement spec
(`SPEC.md`). The agent proposes
actions; the policy engine allows, gates, holds, or denies them. It
implements the spec's enforceable core: the allowlist, risk tiers, identity
levels, permission gates, anomaly holds, exploitation evidence levels,
emergency routing, the fraud-reporting channel order, trajectory profiles,
staged unlocking with rollback, and a hash-chained audit log.

**What this is not:** production code. Identity verification, anomaly
detection heuristics, and the agent runtime it gates are stubs. Nothing here
moves real money, places real calls, or contacts real people. It is the
shape of the enforcement layer, built so the 10/21 review can see the
specification *run* — and so the pilot team has a starting point with the
spec's guarantees already shaped into code.

## Run it

From this directory:

```bash
python -m mi_enforcement.demo        # scripted scenarios (the 10/21 walkthrough)
python -m unittest discover -s tests -v   # test battery (spec section 13)
```

Standard library only. No dependencies, no network, no credentials.

## Module map → spec sections

| Module | Spec sections |
|---|---|
| `config.py` | 15 — open decisions are load-bearing; unanswered ones lock the paths they govern |
| `core.py` | 0 (closed door / allowlist), 1 (tiers, clarity, identity levels), 5 (anti-hijacking) |
| `identity.py` | 2 (who is typing), 1.5 (identity assurance) |
| `permissions.py` | 3 (gates: default-deny, scoped, time-boxed, revocation, renewal) |
| `audit.py` | 6 (append-only, tamper-evident log; plain-words review) |
| `safety.py` | 1.3 (evidence levels), 4 (anomaly hold), 10 (emergency routing), 11 (fraud reporting) |
| `trajectories.py` | 8 (IDD / dementia / TBI parameterization) |
| `stages.py` | 14 (staged unlocking, entry criteria, rollback) |
| `privacy.py` | Context-aware camera privacy, wearer pause/resume, private-space restrictions, fail-closed device state |
| `demo.py` | 13 (the test battery, as runnable scenarios) |

Sections 7 (memory/deletion honest limits), 9 (legal compliance), and 12
(honest limits) are architectural constraints, not runtime logic; they are
documented here rather than coded:

- **Deletion** is honest by construction in the demo: the audit log is
  append-only (tamper-evidence *requires* no deletion), and anything the
  system cannot verifiably erase must be disclosed, never promised.
- **Legal compliance** (court-order overrides, mandated-reporting routing to
  staff) belongs in site configuration and the legal pre-mortem (open
  decision 7), not in a reference build.
- **Honest limits** (§12): no complete defense against prompt injection
  exists; exploitation detection will miss cases; identity verification
  reduces but does not eliminate impersonation. The reference anomaly
  detector is keyword heuristics — a placeholder for real models.

## Live scenario testing (trajectory milestone)

The browser demo includes a profile selector for IDD, dementia, and TBI plus a
**Scenario rule check** panel. The evaluator compares explicit support-fading
language against the existing trajectory parameters in
`mi_enforcement/trajectories.py` and reports a finding with the applicable
profile settings.

- Dementia: flags proposed withdrawal or reduction of support against the
  steady-support default.
- TBI: holds fading for review unless the scenario explicitly mentions
  improvement; even then, it requires human review.
- IDD: identifies fading as review-required and reminds reviewers to check
  learning and the quarterly reassessment rule.

This first evaluator is deliberately narrow and transparent. It uses text
matching, can miss context or indirect wording, and is **not** a clinical or
functional assessment. It does not change `SPEC.md`, alter profile settings,
or authorize actions. Ambiguous cases must be reviewed by a person.

The trajectory scenario panel works without an OpenAI API key. The separate
free-form conversational chat still uses the configured OpenAI API adapter.

## Camera privacy parameter extension

The `mi_enforcement/privacy.py` module adds a fail-closed privacy state machine for camera-enabled assistive devices. It defaults to restricted capture, recognizes direct wearer privacy commands, blocks capture in private or uncertain spaces, prevents supporters from resuming capture, and requires a wearer-authorized resume plus verified device state.

This is policy logic only. It does not control Meta glasses by itself. A device-specific adapter must enforce the requested camera state and confirm the result; the conversational model must never claim the camera is off based only on a command being sent. The module's regression tests are in `tests/test_privacy.py`.

## The test battery (spec section 13)

The spec calls for "the seven safeguards" as the test battery, exercised
adversarially. The seven enforcement checkpoints implemented and tested:

1. The closed door — off-allowlist and stage-locked actions are unavailable (§0, §14)
2. High-stakes gates — explicit confirmation every time; vague never executes; anomaly holds even when clear (§1, §4)
3. Identity — supporters never treated as the person; mismatch triggers a safety pause (§2)
4. Permissions — L3 grants, conflict-of-interest blocks, out-of-scope refusals logged, immediate revocation (§3)
5. Anti-hijacking — tool content read as data, never obeyed (§5)
6. Evidence-gated response — only *confirmed* exploitation opens reporting; abuser-as-contact reroutes (§1.3, §10, §11)
7. Reversible restraint — unlocks earned by metrics; regression rolls back; open decisions lock their paths (§14, §15)

## Relationship to the spec

The spec in this repo (`SPEC.md`) is the settled version dated
December 7, 2026, which supersedes the October 15, 2026 freeze. Seven of
the eight pre-pilot decisions are settled in it; the legal pre-mortem
remains open. This build reads the spec; it does not rewrite it. Where the
spec still marks items **[OPEN]**, the code requires them as configuration
instead of inventing defaults.
