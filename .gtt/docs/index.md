# GTT Index

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

Every file in this kit: what it is, who owns it, and when it enters an agent's
context. If you read one file to orient yourself, read this one.

This is the canonical map of the GTT scaffold — the Engine (`.gtt/`, including GTT's own
documentation in `.gtt/docs/`), the governed domain (`gtt-domain/`), and the ADE overlay.

Every path below is relative to the project root. See *Workspace hygiene* in
`.gtt/docs/guide.md` for why the split is drawn where it is, and
`.gtt/scaffold/manifest.yaml` for its declarative definition.

---

## Quick links

- Ideas — the input door of the Inbox (`gtt idea add`; see `docs/ideas/README.md` in the repository)
- [Backlog](../../gtt-domain/backlog.md) — Epics, Stories, current focus
- [Completion Report](gtt-completion.md) — durable bootstrap record
- [Context](../../gtt-domain/context/) — L0, governed
- [ADRs](../../gtt-domain/adr/) — L1, accepted decisions
- [Proposals](../../gtt-domain/proposals/) — agent proposals (`PROP-NNN`) awaiting your decision, and promotion packages
- ADR drafts (`gtt-domain/adr/drafts/`) — where the architect writes an ADR (`gtt adr new`)
- [Installation](installation.md) — detailed setup procedures
- [Usage](usage.md) — the normal development loop
- [Autonomy Profiles](method-plans.md) — Light, Medium, Hard, Team: what each one delegates, asks and requires
- [Method Packs](../methods/README.md) — the development methods GTT governs (Vertical Slice, DDD, Hexagonal...), the pack format and the Method Lock
- [Docs](./) — human reference, methodology
- [Scripts](../scripts/) — CI gates and freeze
- [AGENTS.md](../../AGENTS.md) — portable core rules (root)
- [readme-gtt.md](../../readme-gtt.md) — setup and tool support (root)

---

## Start here

| I want to... | Go to |
|---|---|
| Populate GTT for the first time in this project | drop your solution doc at the project root, any name (optional), then run the `gtt-bootstrap` skill |
| Ratify a freshly-bootstrapped context so it becomes read-only | `.gtt/scripts/gtt-freeze.sh` |
| Change the stack, architecture, any directive, or an Epic/Story | `gtt idea add "<text>"` (or `gtt change`, `gtt adr new`): the Inbox, `.gtt/docs/agents/operations.md` → *Inbox* |
| See the development line — Epics, Stories, current focus | `gtt-domain/backlog.md` |
| Check whether an L3 change (infra, a manifest) contradicts ratified architecture | `.claude/skills/gtt-drift-response/SKILL.md`, or wait for the `GTT DRIFT SIGNAL` warning |
| Protect a file, class, or method from autonomous agent edits | `.claude/skills/gtt-guard/SKILL.md` — add a `@GTTGuard` marker |
| Request a change to a GTTGuard-protected artifact | `.claude/skills/gtt-propose-change/SKILL.md` (form 5) |
| See what this system is, in one screen | `gtt-domain/context/stack.md` |
| Understand why GTT works this way | `.gtt/docs/docs.md` (Methodology) |
| Set this up in my project | `readme-gtt.md` |
| Run it on Kiro, Codex, Copilot, Cursor, OpenHands, or Antigravity | `.gtt/docs/docs.md` (Portability) |
| See which adapter I get for my ADE | `.claude/skills/gtt-bootstrap/references/ade-overlays.md` or `.gtt/docs/guide.md` → *ADE adapters* |
| Resume work / see current state, regardless of which ADE picks it up | `.gtt/scripts/gtt-status.sh` (regenerates `gtt-domain/session.md`) |
| See what the work did against the frozen design | `bash .gtt/scripts/gtt-observe.sh backlog` |
| Decide on an observation (yours, never an agent's) | `bash .gtt/scripts/gtt-observe.sh accept\|reject\|defer OBS-NNNN --by <you> --apply` |
| Complete a promoted governed change | `bash .gtt/scripts/gtt-freeze.sh` again — a new baseline; there is no unfreeze |
| Make `BLOCKING` hold for every ADE at commit time | `bash .gtt/scripts/gtt-git-hook.sh install --apply` |
| Run every deterministic check before a release | `.gtt/scripts/gtt-validate.sh` |
| Find a concept or section without loading whole documents | `.gtt/scripts/gtt-query.sh` (or the `gtt-retrieve` skill) |
| Moved or renamed an artifact | `.gtt/scripts/gtt-reconcile.sh` (dry-run), then `--apply` |

---

## Governed context — you own it, agents cannot write it once frozen

Pre-freeze (`gtt-domain/.frozen` absent), `gtt-domain/context/` and `gtt-domain/adr/` are the one
exception: `gtt-bootstrap` writes them directly. See `gtt-domain/.frozen` under
*Enforcement* below.

| File | Layer | Contains | Loads |
|---|---|---|---|
| `docs/ideas/IDEA-NNN.md` | — | Your ideas and requests (`gtt idea add`, `gtt change`), exactly as written, each with a trail of dated lines (stage = last line). The only input door; `gtt-domain/change-request.md` is retired | never |
| `gtt-domain/adr/drafts/IDEA-NNN-*.md` | — | The architect's ADR drafts (`gtt adr new`, `gtt adr adopt`); agents read but never write them | never |
| `SOURCE-BRIEF.*` | — | Your original design document, if one existed. Written once by `gtt-bootstrap`, then locked — not present if the context came entirely from conversation | never |
| `gtt-domain/context/stack.md` | L0 | **The map**: stack table, components, topology, observability, dependency rules, boundaries, change log | on demand |
| `gtt-domain/context/architecture.md` | L0 | Architecture in prose, module responsibilities | on demand |
| `gtt-domain/context/constraints.md` | L0 | Hard limits. Kept short because it is always loaded | **always** |
| `gtt-domain/context/principles.md` | L0 | Design principles in force | on demand |
| `gtt-domain/context/solution-vision.md` | L0 | Purpose and non-goals | on demand |
| `gtt-domain/context/glossary.md` | L0 | Terms whose meaning here differs from the usual | on demand |
| `gtt-domain/adr/ADR-*.md` | L1 | Accepted decisions and their rationale | on demand |
| `gtt-domain/adr/ADR-TEMPLATE.md` | L1 | Blank ADR | never |

## Development line — governed like architecture, but not L0

`gtt-domain/backlog.md` holds two kinds of entry, governed differently. An
**Epic** is intent and scope: the human approves it, and adding, removing or
materially changing one is the human's decision. A **Story** is the working
plan of whoever does the work: the ADE creates, splits, implements and closes
Stories on its own, and nobody approves one — see *Backlog* in `AGENTS.md`.
Precedence: L0 → ADR → Epics → Stories → implementation; the backlog never
overrides governed context.

## Staging — agents write here

| File | Contains | Loads |
|---|---|---|
| `gtt-domain/proposals/` | Agent proposals `PROP-NNN-<slug>.md` (written only by `gtt-inbox.sh propose`, each with its REV), `drafts/` (the agent's free drafts), and approved changes' promotion packages (ADR draft + affected context files, staged as a promotion set under `staged/`). Finished ones go to `done/`, rejected ones to `withdrawn/`; nothing is deleted | never |

## Protection registry — derived, self-correcting

GTTGuard (see `AGENTS.md` → *Protected artifacts*) is a sibling to L0/L1,
not part of it — it protects L3 code you opt into protecting, not
`gtt-domain/context/`/`gtt-domain/adr/`.

| File | Contains | Loads |
|---|---|---|
| `.gtt/protection/registry.yaml` | Every `@GTTGuard`-marked artifact, regenerated from source markers by `gtt-guard-sync.sh`. Derived, like a lockfile — never hand-edited; `gtt-check-protection.sh` fails the build if it drifts from a fresh regeneration | never |

## Session state — derived, on demand

Operational context for resuming work across ADEs, not architectural
authority, evidence, or a substitute for an ADR — see `AGENTS.md` →
*Session continuity*.

| File | Contains | Loads |
|---|---|---|
| `gtt-domain/session.md` | Snapshot of freeze/backlog-focus/inbox/proposals/ADRs/GTTGuard state, regenerated by `gtt-status.sh`. Derived — never hand-edited | never |

## Artifact identity and technical index — derived accelerator, identity manifest

See `.gtt/docs/docs.md` → *Artifact identity and the technical index*. Ids survive
moves; reference an artifact as `[[ID]]`.

| File | Contains | Loads |
|---|---|---|
| `.gtt/index/artifacts.json` | Identity manifest: id, type, path, former paths, aliases. Authoritative for identity; changed only by `gtt-index.sh` / `gtt-reconcile.sh` | never |
| `.gtt/index/technical-index.json` | Documents, sections, concepts, relationships, provenance, authority, version. Derived — rebuildable, never authoritative; `gtt-check-integrity.sh` fails on a stale one | never (query it via `gtt-query.sh`) |

## Scaffold definition — declarative, canonical

| File | Contains | Loads |
|---|---|---|
| `.gtt/scaffold/manifest.yaml` | The one canonical, declarative definition of the scaffold: Engine components (including documentation), the governed domain, ADE overlays, and which are required or optional. Data only — no logic; the repository is the source of truth it must agree with | never |

## Instructions — how agents behave

A project has the adapter of every ADE its human chose to have participate, one of
them Primary — see `.claude/skills/gtt-bootstrap/references/ade-overlays.md` and `.gtt/ade.json`.
The rows below marked *(Claude Code adapter)* or *(Kiro adapter)* are present in an
installed project only for participating ADEs; all are shown here because this
source repository is the catalog, not an installed project.

| File | Contains | Loads |
|---|---|---|
| `AGENTS.md` | Portable core rules. Read natively by Kiro, Codex, and Copilot | **always** |
| `.claude/CLAUDE.md` *(Claude Code adapter)* | Imports `AGENTS.md`, adds skill routing | **always** |
| `.claude/rules/implementation.md` *(Claude Code adapter)* | Rules for `src/`, `tests/`, `lib/` | on matching files |
| `.claude/rules/infrastructure.md` *(Claude Code adapter)* | Rules for `infra/`, `deploy/`, CI | on matching files |
| `.kiro/steering/gtt-implementation.md` *(Kiro adapter)* | Kiro mirror of the above | on matching files |
| `.kiro/steering/gtt-infrastructure.md` *(Kiro adapter)* | Kiro mirror of the above | on matching files |
| `.gtt/scripts/gtt_protect.py` | ADE-neutral write protection and session context for hook-capable ADEs. Holds the decision core - byte-identical to the one in `.claude/hooks/protect-l0.py` - for governed paths, machinery, the freeze marker, the governance ledger, promotion scripts and staged patches, human-only acts, Git-hook bypass and `BLOCKING` path boundaries, plus GTTGuard; each ADE's payload in and its deny shape out (`hook --format antigravity|cursor|openhands`). Fails open, but warns when a declared `BLOCKING` boundary could not be evaluated; unverified inside those ADEs | Cursor, OpenHands and Antigravity hooks |
| `.cursor/hooks.json`, `.openhands/hooks.json`, `.agents/hooks.json` | The hook registrations that point Cursor's `preToolUse`/`sessionStart`, OpenHands' `pre_tool_use`/`session_start` and Antigravity's `PreToolUse` at `gtt_protect.py` | Cursor / OpenHands / Antigravity |
| `.agents/rules/gtt.md`, `.agents/rules/gtt-implementation.md`, `.agents/workflows/gtt.md` *(Antigravity adapter)* | Antigravity workspace rules and the `/gtt` workflow: the first rule always on (read `AGENTS.md` in full, run the session service and start or resume an open Initial Design Questionnaire, governed paths, the `@gtt` marker, where the procedures are), the second attached to implementation files. GTT owns only these three files and `.agents/hooks.json`, never the host's `.agents/`, which is shared with other ADEs | Antigravity |
| `.cursor/rules/gtt.mdc`, `.cursor/rules/gtt-implementation.mdc` *(Cursor adapter)* | Cursor project rules: the first always applied (governed paths, the `@gtt` marker, where the procedures are), the second attached to implementation files. GTT owns only these two files, never the host's `.cursor/` | Cursor |
| `.agents/skills/gtt/SKILL.md` *(OpenHands adapter)* | OpenHands repository skill: which section of `AGENTS.md` governs which situation, and the rule that a governed decision is never taken in an unattended run. `AGENTS.md` itself is OpenHands' always-on entry point | OpenHands |
| `.github/instructions/gtt.instructions.md` *(Copilot adapter)* | Points Copilot at `AGENTS.md` and the governed directories (`gtt-domain/context/`, `gtt-domain/adr/`) as the canonical source; no duplicated methodology. `applyTo: "**"`, at a path Copilot reads | Copilot, on every request |

## Procedures — load only when invoked

| File | Invoked when |
|---|---|
| `.claude/skills/gtt-bootstrap/SKILL.md` | first time populating `gtt-domain/context/`, pre-freeze, right after cloning the kit |
| `.claude/skills/gtt-propose-change/SKILL.md` | triaging the inbox (the table of results: work, covered, scope, spec, arch, non-goal, ask) and registering proposals with `gtt-inbox.sh propose` / `supersede` — architecture, context, conflict, a development-line (Epic/Story) change (form 4), or a change to a GTTGuard-protected artifact (form 5) |
| `.claude/skills/gtt-adr/SKILL.md` | a change was approved and needs recording — drafts the ADR, the affected context files, and the promotion set (`gtt-stage.sh`) together (architecture/context changes only — a backlog-only or GTTGuard-only change does not get an ADR) |
| `.claude/skills/gtt-audit/SKILL.md` | checking whether context still matches the code, or whether `gtt-domain/backlog.md` is reconciled with defined Epics/Stories — also the scheduled sweep counterpart to the drift detector below |
| `.claude/skills/gtt-drift-response/SKILL.md` | a `GTT DRIFT SIGNAL` fired, `gtt-audit` found a divergence, or you're asking whether an L3 change contradicts ratified architecture — stages the same promotion-script package as `gtt-adr` |
| `.claude/skills/gtt-retrieve/SKILL.md` | locating a concept/section or an artifact's relationships, or reconciling a move — through the technical index instead of scanning Markdown |
| `.claude/skills/gtt-guard/SKILL.md` | marking or unmarking a `@GTTGuard`-protected file/class/method, then syncing the registry |

## Enforcement — costs zero context

| File | Does |
|---|---|
| `gtt-domain/.frozen` | The regime marker and the governance baseline: when, by whom, the baseline commit, a digest of the governed state, and earlier freezes as history. Absent = pre-freeze, `gtt-domain/context/`/`gtt-domain/adr/` are agent-writable. Present = the design is the authority (the code stays free). Human-written only, via `gtt-freeze.sh`; versioned, not ignored |
| `.gtt/scripts/gtt-freeze.sh` | Run by the Solution Designer to ratify: validates L0 has real content and well-formed boundaries, then writes `gtt-domain/.frozen` with the baseline. Run again after a promoted change it records a **new** baseline (refused while a `GOVERNANCE` observation is undecided); on an unchanged governed state it does nothing. There is no unfreeze |
| `.gtt/scripts/gtt-observe.sh` / `.gtt/scripts/gtt_observe.py` | The observation engine (the Work plane): compares the project with the frozen governed state — Git, filesystem, dependency manifests, GTTGuard registry, freeze baseline — reads the `gtt-boundaries` block of `stack.md`, raises signals at `NOTICE` / `WARNING` / `GOVERNANCE` / `BLOCKING`, and keeps them, idempotently, in the governance backlog. `observe` is silent unless something is new; `check` fails only on `BLOCKING` or rejected observations (plus undecided `GOVERNANCE` where the Autonomy Profile's gate says so); `accept` / `reject` / `defer` are the human's |
| `gtt-domain/governance-backlog.json` | The governance backlog: every observation still open and the human decisions taken on them. Written only by `gtt-observe.sh`; a signal, never authority. Absent until something is observed |
| `.gtt/scripts/gtt-git-hook.sh` | Installs (the human's choice) a Git pre-commit hook that runs `gtt-observe.sh check`: the first control every ADE shares (skippable with `--no-verify`, so CI stays the guaranteed layer). Never replaces a hook GTT did not write; `install --apply` and `remove --apply` are the human's |
| `.claude/settings.json` | Denies writes to governance machinery unconditionally; registers all hooks below |
| `.claude/hooks/protect-l0.py` | `PreToolUse` (file, shell and mutating MCP tools). Regime-aware: blocks `gtt-domain/context/`/`gtt-domain/adr/` once frozen, and registered `PROP-*`, idea text, ADR drafts and `SOURCE-BRIEF.*` unconditionally; blocks machinery paths always, via shell too, and the `gtt` CLI's human acts (`promote`, `undo`, `freeze`, `idea add`, `change`, `adr new`, `answer`, `inbox park|reopen|reject|priority`...). Exit 2, the reason on stderr |
| `.claude/hooks/protect-guard.py` | `PreToolUse`. Blocks an autonomous edit to a `HUMAN_APPROVAL` entry in `.gtt/protection/registry.yaml` in real time — file-scope blocks the whole file, symbol-scope resolves the exact span live from disk and fails safe to whole-file if resolution is ambiguous. Exit 2 |
| `.claude/hooks/governed-sentinel.py` | `PreToolUse` + `PostToolUse` on shell and MCP tools, governed regime only. Catches what a static reading of a command cannot (a `cd`, a variable, a glob, a script, a promotion under another spelling): if the frozen design, `gtt-domain/.frozen`, `.claude/settings.json`, `.claude/hooks/` or `.gtt/scripts/` changed during an agent's command, it puts them back, archives what the command wrote under `gtt-domain/proposals/withdrawn/`, and tells the agent and the human. The human's own promotions run in their terminal or after `!`, where no hook runs. Never blocks |
| `.claude/hooks/detect-drift.py` | `PostToolUse`, governed regime only. Runs the observation engine after a write and hands whatever is new to the agent as context. Holds no logic of its own; never blocks |
| `.gtt/scaffold/ade/kiro-permissions.yaml` | Template of Kiro workspace permission rules, in Kiro's format. Kiro reads none from a repository: the human installs it per machine (`gtt-ade.sh` points at it) |
| `.kiro/hooks/gtt-protect.json` | Kiro's pre-tool hook (v1 schema): runs `gtt_protect.py hook --format kiro`. Shipped, unverified in the ADE |
| `.github/hooks/gtt-protect.json` | Copilot's `preToolUse` hook (cloud agent and CLI): runs `gtt_protect.py hook --format copilot`; never exits non-zero, because Copilot's hook fails closed. Shipped, unverified in the ADE |
| `.kiro/hooks/detect-drift.json` | Kiro's `PostToolUse` hook (v1 schema) for the same engine (`gtt-observe.sh observe`) |
| `.gtt/scripts/gtt-check-agents.sh` | Agent contract gate: fails when `AGENTS.md` is larger than 24 KiB, when *Non-negotiable rules* starts after its first 8 KiB, when a governance section (Governed regime, The inbox, Human Promotion Boundary, Protected context, Conflict policy, Non-negotiable rules) is missing, or when a section points at a detail file that is not there - an ADE that reads only the beginning (Codex: 32 KiB) must still see every rule |
| `.gtt/docs/agents/bootstrap.md`, `ades.md`, `operations.md` | The detail of the agent contract, moved out of `AGENTS.md` verbatim so that file stays small: bootstrapping, ADE participation, and working inside a governed project. `AGENTS.md` points at each section; they bind as it does | the agent, when a task needs one |
| `.gtt/scripts/gtt-check-stack.sh` | CI gate: an ADR without a map update fails the build; also checks referential integrity of ADR citations and notes when no `gtt-boundaries` block is declared. Also fails when the base ref was frozen and the freeze marker was removed or no longer carries the baseline the base recorded - there is no unfreeze. Resolves the base ref from its argument, the pull request's target branch, the remote's default branch, then `origin/main`; with no base ref it exits 2 in CI (`CI=true` or `--ci`) and says the check did not run elsewhere |
| `.gtt/scaffold/ci/github-actions-gtt.yml` | CI workflow template for GitHub Actions (full-history checkout, `gtt-validate.sh`, `gtt-check-stack.sh --ci`). Owned by the Bootstrap; the human installs it with `gtt-template.sh materialize ci-github-actions --apply` and makes the job a required status check |
| `.gtt/scripts/gtt-check-adapter.sh` | Deterministic validation of the ADE integrations: with no argument, every participating ADE against `.gtt/ade.json` (FAIL if a participating integration is missing or inconsistent, WARN for a detected ADE that does not participate); given a target ADE, the single-ADE matrix of projects that predate `.gtt/ade.json` |
| `.gtt/scripts/gtt-ade.sh` / `.gtt/scripts/gtt_ade.py` / `.gtt/scripts/gtt_manifest.py` | The ADE integration service (Multi-ADE): registry (`list`), candidates (`detect`), `state`, `validate`, GTT-installed surfaces (`owned`), and the mutating `install` / `adopt` / `set-primary` / `record` / `remove` / `update` (dry run until `--apply`). ADE-independent; the Primary ADE holds no authority |
| `.gtt/scripts/gtt-template.sh` / `.gtt/scripts/gtt_template.py` | The Bootstrap's template service: `list`, `show`, `materialize` (dry run until `--apply`, never overwrites) — how a CLI requests the Initial Design Questionnaire instead of carrying a copy |
| `.gtt/ade.json` | Per-project ADE state: participating, primary and excluded ADEs and the ledger (path → sha256) of files GTT installed for them. Written only by `gtt-ade.sh`; not governed context, not authority. Absent in the catalog |
| `.gtt/scaffold/templates/gtt-design-assessment.md` | The Design Assessment: what the Primary ADE writes when a design document exists — area ratings, the minimum floor (stack and datastore decided), the verdict (`STRONG`/`ADEQUATE`/`POOR`), how several documents are resolved, and the strengthening plan with stack options. Owned by the Bootstrap; source material, never a decision | the Bootstrap |
| `.gtt/scaffold/templates/gtt-initial-design-questionnaire.md` | The Initial Design Questionnaire: the ADE-guided elicitation instrument for a project without a sufficient design document. Owned by the Bootstrap; a filled copy is source material, never governed architecture |
| `.gtt/scripts/gtt-check-backlog.sh` | CI gate: fails on duplicate Epic/Story IDs, a status value outside the agreed vocabulary, an Epic that is `Planned` / `In Progress` / `Completed` without its `Goal` or its `Approved`, and a `Completed` Epic with an open Story (`.gtt/scripts/gtt_backlog.py`). Reports, without failing, a `Done` Story with no `Closed` and work under an Epic still `Proposed`. Stories need no approval and are not gated |
| `.gtt/scripts/gtt-check-protection.sh` | CI gate: fails if `.gtt/protection/registry.yaml` drifts from a fresh regeneration, if an artifact/symbol/source fails to resolve, or if a protected artifact changed with no accompanying `gtt-domain/proposals/`/`gtt-domain/adr/` change (the one real-time backstop on Kiro, Codex, and Copilot) |
| `.gtt/scripts/gtt-guard-sync.sh` / `.gtt/scripts/gtt_guard.py` | Regenerates `.gtt/protection/registry.yaml` from `@GTTGuard` markers in source; the shared, deterministic engine both this script and `protect-guard.py` import |
| `.gtt/scripts/gtt-index.sh` / `.gtt/scripts/gtt-reconcile.sh` / `.gtt/scripts/gtt-query.sh` / `.gtt/scripts/gtt_artifacts.py` | Register artifacts and rebuild the derived index / reconcile moves and rewrite links / section-level retrieval; the shared deterministic engine behind all three and the check below |
| `.gtt/scripts/gtt-check-integrity.sh` | CI gate: fails on unreconciled moves, unregistered artifacts, duplicate logical identity, broken/old-path links, unresolved `[[ID]]`, or a stale technical index |
| `.gtt/scripts/gtt-session-context.sh` | Session Memory Service entry point (ADE-independent): runs `gtt-status.sh`, verifies `gtt-domain/session.md`, prints an operational-only payload for an ADE adapter; fails loudly. See `.gtt/docs/docs.md` → *Session memory boundary* |
| `.gtt/scripts/gtt-check-session-adapter.sh` / `.gtt/scripts/gtt_session_adapter.py` | Static conformance of a Session Memory ADE adapter against `.gtt/docs/session-adapter-contract.md`, driven by `.gtt/session-adapters/<ade>.json`; needs no ADE; PASS/FAIL/SKIPPED per item, runtime verification always SKIPPED and reported as declared. Run per adapter by `gtt-validate.sh` |
| `.gtt/session-adapters/<ade>.json` | Declaration of one adapter (coverage N1/N2/N3, events, registration, verification, limitations). Adapter layer, not Core |
| `.gtt/scripts/gtt-run-python.sh` | Launcher for ADE hooks: one Python 3 probe, then `exec`; a missing interpreter is a visible error, never a fallback after the script started |
| `.gtt/scripts/gtt-check-provenance.sh` / `.gtt/scripts/gtt_provenance.py` | The single provenance gate (sub-checks `tags`, `gaps`, `sources`, `preferences`; `--pre-freeze`) and the governance view behind `gtt-status.sh` and `gtt-query.sh --governance`. Deterministic, never authority |
| `gtt-domain/context/sources.md` *(optional, L0)* | Source manifest: declared sources with authority, precedence, version, status and the provenance policy |
| `gtt-domain/working-agreements.md` *(optional)* / `.gtt/local/preferences.md` *(optional, local)* | Team working agreements / a person's own preferences: below governed context, never authority, never session memory |
| `.gtt/scaffold/templates/gtt-sources-manifest.md`, `gtt-working-agreements.md` | Bootstrap-owned templates for the two files above, requested through `gtt-template.sh` |
| `.gtt/scripts/gtt-contract.sh` / `.gtt/scripts/gtt_contract.py` | The CLI-facing Bootstrap contract entry point (contract version 1): `release`, `negotiate` (COMPATIBLE or REFUSE, never modifies), `capabilities`, `operations`, `show`, `run <operation>` (declared operations only, typed arguments, no shell), `check`. See `.gtt/docs/bootstrap-contract.md` |
| `.gtt/scripts/gtt-project.sh` / `.gtt/scripts/gtt_project.py` | Structured project contracts: `detect`, `think` (the THINK Depth recorded in the Design Assessment working copy; fails on a depth nobody decided or a verdict above `POOR` with the floor unmet — run by `gtt-validate.sh` while the copy exists), `status`, `session`, `validation`, `next-id` (next free ADR/Epic/Story id, never reusing a retired one), `interaction` (what the selected plan does without asking and what it asks for), `profile get/set`, `source select/list`, `export-policy`, `clean-plan`, `recovery snapshot/restore` (dry run until `--apply`; derived from the project, never authority) |
| `.gtt/scripts/gtt-source.sh` | Design sources (operations `source.*`): `add` copies a file to `docs/sources/<ID>/v<N>/`, hashes and registers it; `adopt` registers one where it is; `verify` fails if a source was edited; `list`; `impact <ID>` shows the citations a new version affects. Dry run without `--apply` |
| `.gtt/scripts/gtt-design.sh` | The design of each Epic (operations `design.*`): `scaffold EPIC-NNN` creates the draft, `check` proves it complete, `coverage` lists what no Story builds yet |
| `.gtt/scripts/gtt-check-design.sh` | Design gate, part of `gtt-validate.sh` and of the freeze: eight sections, every listed source section cited, every rule and flow in an example, nothing unbuilt when an Epic closes |
| `.gtt/scripts/gtt-approve.sh` | Approves an Epic and its design together, after showing what is approved. Run by the human, never by an agent |
| `.gtt/scripts/gtt_design.py` | The engine behind the four scripts above, and the citation check `gtt-check-provenance.sh` uses |
| `.gtt/methods/<id>.md` | Method Packs: one development method each - what it is, fits when, what it discards, its effect on the design, its Epic design template and its neutral rules. The single source the questionnaire, THINK and the site read | the Bootstrap |
| `.gtt/methods/README.md` | The Method Pack format and the Method Lock format (the `gtt-method` block of `architecture.md`, the `Development method` row of `stack.md`, the rules in its section 5) - the reference the CLI points at | the Bootstrap |
| `.gtt/contract/methods.json` | Method Governance contract: the two setup questions and their extra options ("help me choose", "straight to the main functionality"), the selection rules, the lock format, what is verified where | the Bootstrap |
| `.gtt/scripts/gtt-method.sh` / `.gtt/scripts/gtt_method.py` | Method Governance (operations `method.*`): `catalog` (the packs are well formed - part of `gtt-validate.sh`), `list` / `show` (the questionnaire's options, texts from the packs), `select` (the setup answer; dry run until `--apply`; refused after the freeze), `get`, `lock`, `check` (`--pre-freeze` is run by `gtt-freeze.sh`: lock, ADR, incompatibilities, map rows, backlog cut, design structure), `rules` (the neutral rules a language adapter verifies). Deterministic; reports, never corrects | the bootstrap, the freeze, the CLI |
| `.gtt/development-method.json` | The setup answer to the two method questions (`OPEN` when unanswered or help was asked). State, never authority: it reaches governed context only as the Method Lock. Written only by `gtt-method.sh select` | `gtt-method.sh` |
| `.gtt/scaffold/templates/gtt-design-epic.md` | Template of an Epic's solution design (eight sections); materialized per Epic by `gtt-design.sh scaffold` | the Bootstrap |
| `gtt-domain/context/design/EPIC-NNN.md` | The solution design of one Epic: its complete specification, governed, approved with the Epic | you approve it |
| `docs/sources/<ID>/v<N>/` | A registered source: immutable evidence, with its hash | `gtt-source.sh` |
| `.gtt/scripts/gtt-inbox.sh` / `.gtt/scripts/gtt_inbox.py` | The Inbox engine (operations `inbox.*`, `adr.*`; `gtt-idea.sh` is its alias): `add`, `propose`, `triage`, `supersede`, `park`, `reopen`, `reject`, `drop`, `priority`, `list`, `show`, `adr-new`, `adr-adopt`, `reconcile` (free, derives stage and appends trail lines), `migrate` (from 1.22). State is the last line of an entry's trail; the agent triages and proposes, the human writes, decides and ratifies | you and the agent (through `gtt idea add`, `gtt inbox`, `gtt adr new`) |
| `.gtt/scripts/gtt-change.sh` / `.gtt/scripts/gtt_change.py` | The promotion side of the change flow (operations `proposal.*`, `promotion.*`; `gtt change` is a shortcut for `gtt idea add --type solicitud`): `proposals` / `show` list the drafts and staged sets with their state; `withdraw` archives one in `gtt-domain/proposals/withdrawn/`; `last` / `undo` put back the last promotion while its files are as it left them - a frozen one is re-frozen over the earlier state, never unfrozen | the human (through `gtt change`, `gtt proposals`, `gtt promote`, `gtt undo`) |
| `.gtt/scripts/gtt-review.sh` | The review surface (operation `review`): what changed, what it touches, risks, what the human must decide, the last validation, the next step - at most 12 lines, read-only. `--files`, `--json`, `--gate` |
| `.gtt/scripts/gtt-checkpoint.sh` | Refreshes `gtt-domain/session.md` when the work changed (operation `checkpoint`); never a commit; called by each ADE's end-of-turn hook |
| `.gtt/scripts/gtt-workflow.sh` | Reads and checks `gtt-domain/workflow.md` (operation `workflow.get`); `detect` reports the conventions the project's documents mention and adopts none |
| `.gtt/scripts/gtt-stage.sh` | Prepares a promotion set under `gtt-domain/proposals/staged/<name>/`; applies nothing |
| `.gtt/scripts/gtt-promote.sh` | Applies a staged promotion set: shows the diff, asks `[y/N]`, all or nothing, prints its undo. Run by the human, never by an agent |
| `.gtt/scripts/gtt-preflight.sh` | Rehearses a promotion set and the approvals that go with it in a throwaway copy, and prints what the person's act would be refused for. Writes nothing; the agent runs it |
| `.gtt/scripts/gtt-human.sh` | The proof of a person: `setup` and `disable` are the person's own, on their terminal; after setup no human act writes without their passphrase or a proof signed by `gtt` or Sonar |
| `.gtt/scripts/gtt-conformance.sh` | What a door into GTT must refuse, tried on a disposable project: `terminal`, `sonar`, `mcp` |
| `.gtt/scripts/gtt-run.sh` / `.gtt/scripts/gtt_run.py` | Simple execution (operations `run.*`): `new` a plan, `generate` the sealed script, `check` the review (RUN-01 to RUN-09), `list` what is pending, `execute` (the human's act, `gtt run <n>`: asks once, logs, archives) |
| `.gtt/contract/run.json` | The simple-execution contract: plan grammar, rules RUN-01 to RUN-09, hand-over message (es/en), locations, retention and threshold. Data only |
| `gtt-domain/run/` | Plans (`RUN-NNN-<slug>.md`), the sealed scripts generated from them, `log.jsonl` and `done/` (the last 20). The agent writes plans; only GTT writes the rest |
| `.gtt/scripts/gtt-pending.sh` / `.gtt/scripts/gtt_pending.py` | Pending events (operations `pending.*`): `ask` a question, `decide` a decision, `list`, `record` an answer given in the chat (with the human's exact words), `answer` (the human's act, `gtt answer`), `done` to mark an applied one, `clean` (session start), `check` (PEN-01 to PEN-07), `notice` |
| `.gtt/contract/pending.json` | The pending-events contract: kinds, type lists, limits, key shapes, times, labels and messages (es/en) and the threshold. Data only |
| `.gtt/scripts/gtt-disk.sh` / `.gtt/scripts/gtt_disk.py` | The disk rule: `check` (one line, or what to clean before creating a work copy or launching agents in parallel; never blocks), `status`, `prune` (removes only merged, clean, idle work copies; a dry run without `--apply`) and `set` (the human's act: changes the limits on this machine, warns, recommends the default) |
| `.gtt/contract/disk.json` | The disk-rule contract: default limits (3 work copies, 15 GB, 10 GB free), the bounds a person may set, what does not belong in a work copy and the messages (es/en). Data only |
| `.gtt/local/disk.json` *(optional, local)* | The limits a person set for this machine with `gtt-disk.sh set`; absent means the default. Never committed, never written by an agent |
| `.gtt/contract/findings.json` | The findings contract: planes, the code of every finding with its owner, level, fix and es/en texts, deferred Done-when patterns, parallel-state names. Data only |
| `gtt-domain/pending/` | One file per open question (`ASK-NNN.md`) or decision (`DEC-NNN.md`); normally empty. Only GTT writes it |
| `.claude/hooks/pending-watch.py` | UserPromptSubmit hook: keeps the human's last 10 messages locally for the quote check, opens the turn, tells the agent what to apply or record; silent when nothing is pending |
| `.gtt/scripts/gtt_flow.py` | The engine behind the five scripts above and the static checks `gtt-validate.sh` runs on them |
| `.gtt/scripts/gtt_session_hook.py` | Session Memory adapter for ADEs whose session-start hook answers in JSON (Cursor, OpenHands); only wraps what `gtt-session-context.sh` produces |
| `gtt-domain/workflow.md` | The Git policy of the project: commits, convention, branches and tags, review thresholds. Human-owned; the ADE reads it and never edits it | you |
| `.gtt/scripts/gtt-maintain.sh` | The deterministic work after any operation in one run: GTTGuard registry sync, index rebuild, `gtt-validate.sh`. Brief report by default, `--verbose` for the full output. Under Light it also reconciles unambiguous moves; under the other plans it stops with the command. Never touches governed context |
| `.gtt/scripts/gtt-check-contract.sh` | Gate: the contracts are consistent, versioned and fail closed (no unfreeze operation, no shell in argv, implementations confined to `.gtt/scripts/`, invariants not relaxable) |
| `.gtt/contract/*.json` | The Bootstrap contracts as data (contract version 1): `release`, `capabilities`, `operations`, `profiles`, `export-policy`, `recovery`, `elicitation` |
| `.gtt/methodology.json` / `.gtt/selected-sources.json` | Per-project state written only by `gtt-project.sh`: the Autonomy Profile the human selected (absent = not selected) and language / initial sources selected (a selection is never an authority) |
| `.gtt/tests/bootstrap-acceptance.py` | Bootstrap acceptance tests: drives the contracts as a CLI would on disposable copies; never modifies the project |
| `.gtt/scripts/gtt-status.sh` | Deterministic snapshot of current/governed/pending/proposed/observed/blocked/frozen state, derived from repository artifacts; runs `gtt-observe.sh observe` and regenerates `gtt-domain/session.md` |
| `.gtt/scripts/gtt-validate.sh` | Runs every `gtt-check-*.sh` above in sequence and reports pass/fail/cannot-determine; validates every participating ADE against `.gtt/ade.json` when it exists; otherwise skips (not fails) the adapter check when this repo's own multi-adapter catalog state is detected |

## Human documentation — never loaded by any agent

| File | Contains |
|---|---|
| `.gtt/docs/index.md` | This file |
| `readme-gtt.md` / `readme-gtt.es.md` | What GTT is, setup, tool support — the canonical entry point |
| `.gtt/docs/bootstrap-contract.md` | The Bootstrap contract for the CLI (contract version 1): what each contract is, where it lives, how it is invoked, honest limits |
| `.gtt/docs/session-adapter-contract.md` | Draft contract every Session Memory ADE adapter must meet; GTT Core is ADE-agnostic, adapters are integration-specific |
| `.gtt/docs/installation.md` / `.gtt/docs/installation.es.md` | Detailed installation procedures, manual and agent-assisted |
| `.gtt/docs/usage.md` / `.gtt/docs/usage.es.md` | The normal development loop, the Inbox, freeze model |
| `.gtt/docs/method-plans.md` / `.gtt/docs/method-plans.es.md` | The four Autonomy Profiles in plain words: what GTT does without asking, what the human is asked, what each plan requires, and where each rule is enforced |
| `.gtt/docs/docs.md` | Governance model, layers, enforcement planes, Claude Code vs Kiro vs Codex vs Copilot, upgrading from GTT v1 |

---

## The one flow that matters

```
docs/ideas/IDEA-NNN.md  ->  triage + PROP + REV  ->  you answer  ->  package  ->  `gtt promote <name>`  ->  gtt-domain/adr/ + gtt-domain/context/stack.md
   you write (the Inbox)   agent triages      gtt answer N k    agent stages   the Human Promotion Boundary   blocked for agents
```

The promotion script the
agent stages in `gtt-domain/proposals/` is never run by the agent — see `AGENTS.md` →
*Human Promotion Boundary*. Everything else in this kit exists to make that
flow cheap to run and hard to skip.

---

## What loads on every single session

Only these. Everything else is on demand or never.

- `.claude/CLAUDE.md` (or `AGENTS.md` on Kiro, Codex, and Copilot)
- `AGENTS.md`
- `gtt-domain/context/constraints.md`

If `/context` shows anything else from `gtt-domain/context/`, `gtt-domain/adr/`, or `.gtt/docs/`, something
is importing more than it should.
