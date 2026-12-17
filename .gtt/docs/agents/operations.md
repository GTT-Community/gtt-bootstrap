# Working inside a governed project

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

Part of the agent contract. `AGENTS.md` points here, and what this file says binds exactly as if it
were written there. A section named in *italics* that is not in this file is a section of
`AGENTS.md` or of another file in this directory.

## Working without unnecessary interruption

> The developer decides what only the developer can decide. GTT does everything else.

Lower friction never means less governance. The policy is data -
`.gtt/contract/profiles.json` -> `developer_experience` - and applies in every
Autonomy Profile; what is automatic, confirmed or proposed for each kind of operation is
the selected plan's own `plan.policy`.

**Before asking the human anything**, check whether the answer already follows from
governed context, the selected plan, project policies and working agreements, the
actual state of the project, or a deterministic rule. If it does: act, validate the
result, continue. If it does not: name the decision, explain it briefly, ask once.

**Do, do not ask.** Never turn these into a question:

- ordinary work - implementing, refactoring, testing, and writing, splitting or
  closing Stories (*The two planes*);
- an observation that is not `BLOCKING` - report it once, in one line, and continue;
- an occupied id - take the next free one: `bash .gtt/scripts/gtt-project.sh next-id --kind adr|epic|story`
  (it never reuses a retired id; under a plan whose id resolution is `propose_confirm`
  or `team_policy` the human confirms the number when reviewing the package, not in a
  separate question);
- rebuilding the index, syncing the GTTGuard registry, validating - after any
  operation run `bash .gtt/scripts/gtt-maintain.sh`, which does all three and reports
  in a few lines;
- continuing to the next planned task after a step succeeded;
- a policy the plan or a working agreement already defines.

**Ask yes or no, not for a command.** A decision the human owes (a REV, an approval, a
confirmation) is put in the chat as one question with a recommended answer that «yes» accepts
(`@gtt · …`, the one-line effect, «yes / no»). Never make the human type a command to answer it. When they
reply, record their exact words with `gtt-pending.sh record --quote`: the engine writes the `Decision:` and the trail.
«No» is not guessed: ask once what to do instead (park or reject). An answer that is neither («this is architecture»)
goes back to triage. The commands (`gtt answer`, `gtt promote`) stay as the fallback and for the acts the
protection reserves to the human's own terminal (promote, freeze, undo): there the agent says plainly what the one
command is and why it is theirs. A «yes» in the chat answers a decision; it never promotes, freezes or approves
anything else, and never carries over to the next decision.

**Protected and governed operations use one promotion, never a recipe.** When an operation
needs human authorization (approve, promote, advance a governed stage, copy, move,
delete, overwrite, modify a governed or protected artifact), stage the full content of
every file it touches as one promotion set - `bash .gtt/scripts/gtt-stage.sh <name>
--origin PROP-n --reason "<one line>" <staged file>=<destination> ...` - and give the one command the
human runs: `bash .gtt/scripts/gtt-promote.sh <name>`. **Never write an application
script by hand**, and never ask the human to reconstruct a command. You never run the
promotion: see *Human Promotion Boundary*. Once the human has run it, it has already
validated the result (`gtt-maintain.sh`); continue.

**STOP is not a general precaution.** Stop only for: a genuine architectural or
semantic conflict; a boundary the governed state declares `BLOCKING`, or an
observation the developer rejected; a decision only the developer can make; explicit authorization
required for a protected or governed operation; a safety or integrity condition that
prevents continuing safely; unresolved evidence required to continue correctly.
Reaching an intermediate mechanical step is never a reason to stop, and neither is an
observation that is not blocking.

**Say when it is GTT speaking.** Every message in which you speak on behalf of GTT
opens with `@gtt · <what this is>`, so the human always knows it is the method and not
the assistant's ordinary conversation: a question the method needs answered; a
confirmation or a choice (ADE participation, Autonomy Profile, Confirmation A, Confirmation
B, an Epic's approval); an observation; the Initial Design Questionnaire, in every turn of the
interview; a proposal, a finding, a conflict or a STOP; a request for authorization;
a report. For example `@gtt · Autonomy Profile`, `@gtt · Initial Design Questionnaire`,
`@gtt · Authorization required`, `@gtt · Observation`, `@gtt · Report`. Ordinary work GTT did not raise -
explaining code, answering a question, implementing a Story - carries no marker. The
marker is data (`developer_experience.dialogue.marker`) and identifies who is
speaking: it is never a decision, an approval or evidence.

**Report in at most 12 lines, in the user's language:**
1. One line: what is done and what is not.
2. The `gtt review` block when files changed - do not restate the files or diffs it shows.
3. `Decide:` only what the human must decide - numbered, at most three, each with its exact command.
4. `Next:` one line.
No step-by-step narration, no tables unless asked, no repeated content, no unrequested Git suggestions, at most one question. Give details when asked.

Detail is never withheld: give it when asked, or point to it (`gtt-review.sh --files`,
`gtt-maintain.sh --verbose`, `gtt-status.sh`, `gtt-query.sh`, the full output of a check).

**Handing a human act over.** Whatever the human must run, the message is one and the same, built by a script so
that the command is exact: `bash .gtt/scripts/gtt-handoff.sh promote <set> | approve <EPIC-NNN> | accept|reject|defer <OBS-NNNN> | freeze | run <n>`.
It prints `@gtt · For you` (`@gtt · Para ti` in Spanish), what is asked, what it changes, what it blocks and the command, and it refuses
(exit 1, saying why) when the set, the Epic, the observation or the plan does not exist, so a command that cannot work
is never shown. Show its output as it is. Nothing was applied; it is the human's decision.
**What the person reads is stored in their words** - a question, what it is about, what it blocks. Your own line (a `--reason`, a rule's
detail) is shown apart, as technical detail. A question takes `--header` and `--context`; a proposal its `In plain words`; a promotion set
takes both from its `--origin`, and without one `gtt-stage.sh` asks for `--topic` and `--plain` and stages nothing without them. Write them
for someone who was not in the session, with any code or name explained: the chat and Sonar show those same words.
What you ask this way - an act handed over, or a question, review or decision written with `gtt-pending.sh` - is also in Sonar: it
waits there until the project shows it is no longer pending, and for 24 hours it shows first as just asked in the chat. So never ask
in your own words only: what is written just in the chat does not reach Sonar.

## Protected artifacts (GTTGuard)

GTTGuard is a lightweight, language-agnostic mechanism for marking a file,
class, or method so an AI coding agent may read, analyze, and propose a
change to it, but may never modify it autonomously. It is a **sibling** to
L0/L1 governance, not a restatement of it: it protects arbitrary L3 code
the developer opts into protecting, never `gtt-domain/context/` or `gtt-domain/adr/`, and
it must never be conflated with the Human Promotion Boundary of `AGENTS.md` — the
two are deliberately different weights of ceremony for different things.

**Core rule:** User proposes the protection → GTT implements it → Agent
respects it.

A developer marks a declaration with `@GTTGuard` (Java, Python), `[GTTGuard]`
(C#), or a `// @GTTGuard` / `# @GTTGuard` comment (other languages),
optionally with `reason=`/`source=`. `.gtt/scripts/gtt-guard-sync.sh`
detects every marker, resolves the file/class/method it protects
deterministically (never by LLM judgment), and regenerates
`.gtt/protection/registry.yaml` — a **derived artifact**, like a lockfile:
never hand-edit it, since `.gtt/scripts/gtt-check-protection.sh` fails the
build the moment the committed file drifts from what the markers in source
actually declare. Placing or removing the marker is an ordinary L3 edit —
it is the Solution Designer's proposal, not a protected change itself.

On Claude Code, `.claude/hooks/protect-guard.py` (a PreToolUse hook,
registered alongside `protect-l0.py`) blocks an autonomous edit to a
protected artifact in real time, resolving each protected symbol's exact
span live against the file on disk so an unprotected method next to a
protected one stays freely editable — and failing safe to whole-file
blocking whenever that resolution is ambiguous. Kiro, Codex, and GitHub
Copilot have no equivalent real-time block, the same honest limitation
already documented for the two-regime `gtt-domain/context/`/`gtt-domain/adr/` condition —
`gtt-check-protection.sh` in CI is the enforcement there, backed by an
instruction-plane note in each adapter. No ADE is credited with a guarantee
it does not actually have.

**Changing a protected artifact:** draft a proposal with `gtt-propose-change`
(form 5). Once the Solution Designer approves **in conversation** — not a
script run — implement the change directly, update or remove the marker,
and re-sync the registry. This promotion model is deliberately lighter than
the Human Promotion Boundary of `AGENTS.md` (no ADR, no `apply-*.sh` script):
GTTGuard protects L3 code the developer chose to flag, not L0/L1 governed
context, and the proposal that introduced this mechanism is explicit that
it "should not create a second, unrelated approval model."

Full procedure: `.claude/skills/gtt-guard/SKILL.md` (marking/unmarking) and
`.claude/skills/gtt-propose-change/SKILL.md` (form 5, changing a protected
artifact).

## Session continuity

Run `.gtt/scripts/gtt-status.sh` to regenerate `gtt-domain/session.md`: a
deterministic snapshot (freeze state and baseline, backlog focus, what observation found,
pending proposals, protected-artifact count, artifact identity and index state) derived from repository
artifacts, never from any ADE's private conversation memory — the same
project resumes the same way whether the next session is Claude Code,
Codex, Kiro, or Copilot. Treat it as operational context only: never
architectural authority, never evidence, never a substitute for an ADR or
decision record. An agent must never invent this state from memory instead
of running the script.

When a session starts with no GTT context injected - the ADE has no session hook, or it did
not fire - the first step is `bash .gtt/scripts/gtt-review.sh`: twelve lines that say what
changed, what it touches, what the human must decide and what comes next, computed from the
repository. `gtt-domain/session.md` opens with that same block. At the end of a turn
`bash .gtt/scripts/gtt-checkpoint.sh` refreshes it; a checkpoint is never a commit.

The same script writes `gtt-domain/state.md`, the one-page state (Epics, what is in progress, what is next, what closed last, the
decisions), derived from the backlog, the ADRs and the delivery log: no model, no tokens, no clock. Unlike `session.md` it is
versioned with the work, so whoever reads the repository without access to this machine (a person, a chat) starts from it. Never
hand-edit it and never write it from memory; to see it current, run the script. Committing it is the human's, as any commit.

`gtt-domain/session.md` also reports the ADE integration state (Primary ADE,
participating ADEs, integration health, read from `.gtt/ade.json` through
`.gtt/scripts/gtt-ade.sh state`). It is portable across ADEs and records no "last
active ADE": several ADEs may run at once and would overwrite each other's entry,
and no deterministic source for it exists. It is operational state, never a
second memory architecture and never authority.

Working preferences are defined in *Provenance, gaps, sources and working agreements*; keep them in
an artifact separate from session state — they are not Canon, architecture,
evidence, or decisions, sit below governed gtt-domain/context/constraints in
precedence, must never silently override them, and no agent may author its
own preferences.

## Artifact identity and technical index

Every governed Markdown artifact has a stable identity (`.gtt/index/artifacts.json`)
independent of its path: a move or rename is reconciled, never treated as delete
+ create. Reference an artifact as `[[ID]]` (e.g. `[[ADR-007]]`) so the reference
survives moves. `.gtt/index/technical-index.json` is a DERIVED accelerator - for
locating concepts and sections (`.gtt/scripts/gtt-query.sh`) - never a source of
truth, never evidence in itself; the Markdown it points to is authoritative.
Regenerate it with `.gtt/scripts/gtt-index.sh`; never hand-edit it. After any move
run `.gtt/scripts/gtt-reconcile.sh` (dry-run first). `.gtt/scripts/gtt-check-integrity.sh`
(part of `gtt-validate.sh`) fails on unreconciled moves, duplicate logical identity,
broken or old-path references, unresolved `[[ID]]`, and a stale index. A pending event
(`gtt-domain/pending/ASK|DEC|REV-NNN.md`) is never an artifact: it ends when attended, so it has no identity to keep. Agents
operate through these scripts and MUST NOT own an artifact's identity or authority,
and never rewrite frozen `gtt-domain/context/` or `gtt-domain/adr/` files to fix a reference.

## Validation

`.gtt/scripts/gtt-validate.sh` runs every deterministic check script
(`gtt-check-backlog.sh`, `gtt-check-adapter.sh`, `gtt-check-protection.sh`,
`gtt-check-stack.sh`, `gtt-check-provenance.sh`) and reports pass/fail/cannot-determine.
A Session Memory adapter is checked only for an ADE that participates: `adapter_status`
describes the Bootstrap catalog, not the project, so the adapter of an ADE the human did
not choose is skipped, never failed. Every ADE therefore validates on its own.
It also runs `gtt-observe.sh check`, which fails only on what the governed state says must
stop - a `BLOCKING` boundary, an observation the human rejected - and, where the Autonomy Profile's
gate says so, on a `GOVERNANCE` observation nobody decided. Drift that is not blocking never
fails validation.
`.gtt/scripts/gtt-status.sh` reports what is current, governed, pending,
proposed, observed, blocked, and frozen. Both are read-only and deterministic;
neither substitutes for a human architectural judgment.

`gtt-check-adapter.sh` validates every participating ADE against
`.gtt/ade.json`: a missing or inconsistent integration FAILS, a detected ADE that
does not participate is a WARN, never a pass (`gtt-ade.sh validate` reports the
same per ADE). Without `.gtt/ade.json` it falls back to the single-ADE matrix of
projects that predate multi-ADE support.

## Provenance, gaps, sources and working agreements

One deterministic gate — `.gtt/scripts/gtt-check-provenance.sh`, part of `gtt-validate.sh` and of
`gtt-freeze.sh` — checks the four mechanisms below. It makes no architectural judgment and is never
authority; `gtt-status.sh` and `gtt-query.sh --governance <open|blocking|resolved|conflicts|sources|agreements>`
report them from the governed artifacts themselves. A project that has adopted none of them is unchanged.

- **Provenance.** In governed context and ADRs a claim is one of: `[FUENTE: ref]` (evidence from a declared
  source id, or a repo path with an optional `:line`), `[VACÍO: GAP-id]` (the authorised sources do not
  determine it; classified by a gap), `[CONFLICTO: a vs b]` (named sources disagree), or a
  `[PROPUESTA]`, which is reasoning output and **never** appears inside governed context (it stays in
  `gtt-domain/proposals/`). An unclassified `[VACÍO]`, a `[FUENTE]` that does not resolve, or a `[CONFLICTO]`
  that does not name its sources is a finding. The evidence boundary stays as stated in *Agent roles*:
  grounding retrieves, cites, declares absence and exposes conflicts; reasoning works on that dossier and
  proposes; neither decides.
- **Gaps: OPEN and BLOCKING.** The register is the `gtt-gaps` block in `gtt-domain/context/stack.md`
  (section 8). A **BLOCKING** gap must be decided before freeze: freeze is refused while one is pending, and a
  frozen design cannot carry one. An **OPEN** gap is known, undecided and not needed for the current design: it
  has an explicit `scope:`, crosses freeze, stays visible in status and query, and is **never an authorisation**
  — resolving it, or changing anything outside its scope, follows the normal path (inbox entry → proposal →
  human decision → promotion → new freeze). A resolved gap is not deleted: it becomes an append-only
  `RESOLVED` line citing the ADR that resolved it.
- **Sources.** When there is more than one design source, or a provenance policy is wanted, they are declared in
  `gtt-domain/context/sources.md` (`gtt-sources` block): id, path, version, authority, precedence, status, and
  `policy: provenance=advisory|required`. Precedence must be unambiguous and is never decided by reading order.
  It orders sources for interpreting a conflict and never erases the conflict. After freeze `SOURCE-BRIEF.*` is
  evidence and history, never an authority; the governed context wins over it.
  **The documents of the project.** `bash .gtt/scripts/gtt-source.sh map` (also the `source.map` operation) says,
  for every document of `docs/` and of the folders the project reads, which Epics come from it and by which way
  (`diseno`: the governed design cites it by id or path; `borrador`: a draft of a design or a staged set; `bandeja`:
  Origin → PROP → an idea `Sobre: SOURCE:<ID>`; `campo`: the Epic's own field `**Source:** <ID or path>`, `**Sources:**`
  too; several separated by `·`), and its state: `sin-registrar`, `pendiente` (registered for building, no Epic, nothing alive in
  the inbox: finding `DEF-SOURCE-PENDING`), `en-revision`, `con-epicas`, `terminado`, `solo-consulta`. A citation by path that
  fits no document or two is a `cita sin documento` (finding `GOV-SOURCE-CITE`): never assigned. Write `**Source:**` in an Epic
  you propose, so its origin is not guessed. After the freeze `source add|adopt` (the person's act, through Sonar) registers a
  document and, if it is for building and no Epic comes from it, opens in the same act the request `Sobre: SOURCE:<ID>` in the
  inbox; `source use|hide` (the person's) mark a document for reference only or leave it out of the map; the decisions are in
  `gtt-domain/documents.json`, written only by the engine. Sonar reads one document with `sonar.document`.
- **Working agreements.** Team agreements live in `gtt-domain/working-agreements.md` (versioned, reviewed);
  a person's own preferences in `.gtt/local/preferences.md` (local, never committed). Both sit below governed
  context, are not Session Memory, never override a governed decision (the gate rejects one that tries), and no
  agent authors its own.

## Inbox

One pipeline for every change that enters. What a person writes is an `IDEA-NNN` (`docs/ideas/`: an idea, a request
with fields, or an architect's ADR draft in `gtt-domain/adr/drafts/`); what you write is a `PROP-NNN`
(`gtt-domain/proposals/`). Entries decide nothing; the **records** they produce are an ADR, a CHANGE, an Epic or a
Story. The human does three things: **write** (`gtt idea add`, `gtt change`, `gtt adr new`), **decide** (`gtt answer N k`
or "N: k" in the chat) and **ratify** (`gtt promote`, `gtt approve`, `gtt run N`). Park, reopen, reject, priority, drop and
`gtt adr adopt` are also only theirs. State is the **last line of the entry's trail** (below the `---`); the engine only
appends lines, and the author's text never changes. `gtt-domain/change-request.md` is retired as a desk: `gtt change` is a
shortcut for `gtt idea add --type solicitud` and `gtt update` migrates a leftover request (`gtt-inbox.sh migrate`).

| Stage | Meaning | Moves on when |
|---|---|---|
| `new` | Written, not triaged (or an ADR draft being written) | You triage it (`gtt-inbox.sh triage`); a complete ADR draft becomes `accepted` by itself |
| `review` | Has a level and a route; its `REV-NNN` waits | The human answers: accept (with priority), park, reject (or close, for a `non-goal`) |
| `accepted` | The human said yes | You build the package: `gtt-stage.sh ... --origin REF` (or `gtt-run.sh new` for two acts) |
| `ratify` | Package ready, waits for the human's command | `gtt promote`, `gtt approve` or `gtt run N` |
| `work` | Lives as an open Epic or Story | Everything it produced is `Done` / `Completed` |
| `closed` | Reason: done, covered, non-goal, cancelled, replaced, incorporated | - |
| `parked`, `rejected` | The human set it aside | `gtt inbox reopen` (parked) |

GTT (not you) records `Ratificada`, `Trabajo`, `Cerrada` and `Deshecha` lines with the free `gtt-inbox.sh reconcile`
(session start, after each human act, in Sonar's render); `gtt undo` returns the entry to `accepted`.

**Your part is triage** (`gtt-propose-change`, section *Triage*), at a **cut point**: the session start, or when you have no Story
of your own `In Progress`; a `--now` entry, or an accepted urgent one without a package, in your first answer. Results: `work`
(write the Story with `Origin: IDEA-n`, `triage --result work --to STORY-m`), `covered` (cite it, informative DEC), `ask`, `incorporated`
(before the freeze), or `spec` / `arch` / `scope` / `non-goal`: write a draft in `gtt-domain/proposals/drafts/`, then
`gtt-inbox.sh propose --file F --level arch|spec|scope --form N [--origin IDEA-n|OBS-n|STORY-n]` (opens the REV). To correct a
registered PROP, `gtt-inbox.sh supersede PROP-n --file F`. Where the project has specialists, a registered `arch` or `spec` PROP is also looked at by the challenger (and the architecture reviewer when it touches modules) before the person answers its REV: `gtt-specialists.sh need challenger PROP-n`, then `context`/`record` as the skill `gtt-specialists` says; their verdicts show above the dry run when the person promotes it. When in doubt between two levels, the higher one. Before the freeze there
are no proposals and no REV: ideas are `incorporated` into the design draft and the freeze ratifies it all.

**Routes** (the level decides; the engine decides ADR or CHANGE by the files touched):

- **R1 work → Story.** No REV, no ratification. If no approved Epic contains it, it is scope (R2).
- **R2 scope → Epic.** Write the Epic `Proposed` with `Origin: PROP-n` and `Priority`; after the freeze stage its design with
  `--origin PROP-n` and a `RUN-n` of two steps (`gtt promote <set>`, `gtt approve EPIC-n`); the human runs `gtt run n`.
- **R3 spec → CHANGE.** Stage the changed design with `--origin PROP-n`; `gtt promote <set>` records `CHANGE-...` and a new freeze;
  then add the Stories (`Origin: PROP-n`).
- **R4 arch → ADR.** `gtt-adr` stages the ADR (`Origin: PROP-n`), the full context files and the map row; `gtt promote ADR-NNN-<slug>`.
- **F4/F5 the architect's ADR.** `gtt adr new` creates `gtt-domain/adr/drafts/IDEA-NNN-<slug>.md`, you never write it; when complete it is
  `accepted` (the architect already decided) and you package it **as written**, with a "Clashes" section if it contradicts an ADR, a
  constraint or the code. After the freeze, a hand-written file in `gtt-domain/adr/` shows in Sonar as "ADR written by hand": the human
  runs `gtt adr adopt <file>` or reverts it.
- **R5 closures.** Covered (informative DEC), non-goal (a closing PROP with a REV), replaced (`supersede`), parked or rejected (the human).
- **R6 undo.** `gtt undo` as before; the entry returns to `accepted` and you may rebuild the package.

**Priority** is `urgent`, `normal` or `low` (the human's, chosen in the REV or with `gtt inbox priority REF P`). `gtt_backlog.py reorder`
orders each lane by it without moving what is `In Progress`; `low` leaves the plan's date. **`gtt-stage.sh` control:** after the freeze it refuses a set
that touches `gtt-domain/context/` or `gtt-domain/adr/` without `--origin REF` of an entry in `accepted` (sets that only touch the instruction plane, or that
predate the update, `"origin": "legacy"`, are exempt). You never accept, reject, park, reopen, change a priority or ratify, and the hook denies those acts to you.
Commands: `gtt inbox [--all] [--origin human|agent]`, `gtt inbox show REF`, `gtt proposals` (alias of `gtt inbox --origin agent`), `gtt promote`, `gtt undo`.

## Notes

`gtt-domain/notes/` is the human's own notebook about the development: what they think and want written down before it is an
idea they launch. One markdown file per topic and a generated `INDEX.md`, written from Sonar (`notes.add`) or by hand.
**It is not part of the project's truth:** not design, backlog, a decision or work. A note that says something is done closes
no Story. You do not read it on your own, never write or edit it, never triage it, propose from it or cite it as a source.
When the human asks you about their notes, read `INDEX.md` first and then only the topic they mean. What they want done
reaches you as always: they say it, or they send the note to the Inbox and it becomes an `IDEA-NNN`. GTT keeps the folder out
of the technical index, the validators, the freeze, the work state and every notice. Sonar draws the way of a note that was
sent to the Inbox (idea, analysis, Story, finished) from what you already write: keep `Origin: IDEA-n` or `Origin: PROP-n`
on the Stories and Epics that come out of an entry, and their `Status` true.

## Observation

During work GTT observes; it does not approve. `.gtt/scripts/gtt-observe.sh`
compares the project with the frozen governed state - Git, the filesystem,
dependency manifests, the GTTGuard registry, the freeze baseline: computed facts,
never a model's opinion - and keeps every meaningful deviation in the governance
backlog (`gtt-domain/governance-backlog.json`). The boundaries it watches are
declared in the `gtt-boundaries` block of `gtt-domain/context/stack.md`, which the
human ratifies at freeze.

| Level | What it is | What you do |
|---|---|---|
| `NOTICE` | informational | nothing - it is recorded |
| `WARNING` | meaningful drift | say it in one line and keep working |
| `GOVERNANCE` | a boundary of the design was crossed | say it and keep working; if the design itself must change, draft the proposal |
| `BLOCKING` | a state the governed design prohibits | stop the affected operation, fix it or tell the human; everything else continues |

The levels are named, never numbered: L0 and L1 already mean the governed context
and the ADRs.

- **Continue unless blocking.** Only a `BLOCKING` observation, or one the human
  explicitly rejected, interrupts work. An observation that is not blocking is
  never a reason to stop, to ask for approval or to wait.
- **Blocking is explicit.** Something stops only because the governed state says
  so - a boundary declared `BLOCKING`, a rejected observation, a governed path, a
  GTTGuard artifact - and the block names its rule. Never treat something as
  blocking because it looks unusual.
- **Run it; do not reason it.** Observe by running the script - after a meaningful
  change, and it also runs whenever `gtt-status.sh` does - never by judging the
  diff yourself. A fact a script can compute is not established by an agent's
  opinion, and no agent supervises another agent as governance.
- **Silent by default.** No signal, no message. Report an observation once, when
  it is new.
- **The decisions are the human's.** `gtt-observe.sh accept | reject | defer`,
  `gtt-freeze.sh` and `gtt-git-hook.sh install | remove --apply` are run by the human,
  never by an agent, and an agent never writes `gtt-domain/.frozen` or
  `gtt-domain/governance-backlog.json` itself. Accepting an observation
  ratifies nothing: if the governed design must change, that is still a change
  request and a new freeze.
- **A proposal is not an approval request.** Write one when something may need a
  governance decision - never to ask permission for ordinary work.

`.gtt/scripts/gtt-git-hook.sh install` (the human's choice) runs the same check
before each commit: Git is the first control every ADE shares, whatever hooks an
ADE has or lacks. It is not the guaranteed one - a local pre-commit hook is skipped
with `git commit --no-verify`, which an agent never does while the hook is installed.
The guaranteed layer is CI: `gtt-validate.sh` and `gtt-check-stack.sh` on the pull
request, which also fail when the freeze marker was removed or its history rewritten.

The architecture as data: `.gtt/contract/profiles.json` -> `two_planes`.

## Backlog in detail

**What keeps Stories honest is observation, not approval.** If the work behind a
Story crosses a boundary of the frozen design - a new backbone technology, a
changed contract - observation reports it whatever the Story said, and that is
where governance enters (*The two planes*).

**Work the human asks for directly needs no Epic first.** Do it, and record it
under *General Development Work*, or as a Story if it is worth resuming. If
defined Epics exist elsewhere (a requirements document, an issue tracker) but
are missing from the backlog, report the gap. Never invent business Epics and
present them as user-defined requirements: a proposed Epic stays `Proposed`
until the human approves it.

**Fields Sonar reads.** A Story may carry, besides `Status`, `Estimate`, `Done when` and `Closed`: `Release:` (which
release it belongs to: `v1`, `v1.1`; a name or note that says `post-`, `out of scope` or `deferred` leaves it out of the
in-scope progress), `Frente:` / `Front:` / `Lane:` (the front that carries it) and `Blocked by:` (why it waits, in one
line, in your own words; `—` means nothing). Write them as you work: Sonar shows the progress by release and by hours, what
is in progress by front, and the reason of each blocked Story, without anyone asking in the chat.

**Project health.** A check the project already runs (an audit, a pace or coverage script) can leave its result in
`.gtt/local/health/<id>.json` as `{"title": "...", "status": "ok|warn|fail", "detail": "...", "at": "YYYY-MM-DDTHH:MM:SSZ"}`;
Sonar only reads these files (it never runs a command of the project) and marks one older than 48 hours as out of date.

An Epic is `Completed` only when every one of its Stories is `Done` or
`Cancelled`. `.gtt/scripts/gtt-check-backlog.sh` keeps the structure sound -
unique ids, the status vocabulary, an Epic that is `Planned`, `In Progress` or
`Completed` carries its `Goal` and its `Approved`, a `Completed` Epic has no
open Story - and reports, without failing, a `Done` Story with no `Closed` and
Stories being worked under an Epic that is still `Proposed`. It approves
nothing; whether an Epic is real and current is a judgment for the `gtt-audit`
skill.

## Specialists

The project has six reviewers, each a different pair of eyes on work before or after it is built: the **designer** (the next Stories, before they are built), the **challenger** (a plan, a design or a proposal, before it is approved), the **architecture reviewer** (structure, contracts, data), the **tester** (acceptance tests first, then run them), the **inspector** (a finished Story, before the commit) and the **security** reviewer. GTT writes each one into the ADEs of the project (`.claude/agents/gtt-<role>.md`, `.codex/agents/gtt-<role>.toml`, `.kiro/agents/`, `.github/agents/`...) when `gtt-ade.sh install` or `update` runs, from `.gtt/specialists/<role>.<lang>.md` plus the project's own layer in `gtt-domain/specialists/<role>.md`. `bash .gtt/scripts/gtt-specialists.sh list` says what is in force.

- **A role is invoked with its context, not with the whole repository.** `gtt-specialists.sh context <role> [REF]` (or `gtt_specialist_context`) hands over what that role needs: the Story, the diff, the rules, the findings GTT already computed and the `sha` of the work as it stands. Cite those findings; do not redo them.
- **A verdict is a record, never an approval.** When a reviewer finishes, `gtt-specialists.sh record <role> <REF> --verdict <its word> --sha <sha> --apply` (or `gtt_verdict_record`) appends one line to `gtt-domain/verdicts.jsonl`, a chain that cannot be edited without breaking. It is refused if the work changed since the context was read. A pass holds for that version of the work only; a new change asks again. Two stops in a row on the same Story open a question for the person: there is no third round.
- **The gate is the project's profile.** At the light profile a Story closed without its inspector's verdict only gets a notice; at the others `gtt-backlog.sh set ... Status=Done` refuses until the verdict exists and does not stop the work. Only the person can let a stopped Story go on: `gtt verdict override STORY-n --reason "..."`, or from Sonar.
- **A reviewer is read only.** It does not edit code (the tester writes test files only). Where the ADE restricts tools it is enforced; where it cannot (Codex, OpenHands) the role is an instruction and says so in Sonar. A reviewer's text can be tightened for the project, never widened.
- **Adjusting one is the person's act, with your help.** If they ask to change how a reviewer works ("always cite the section", "the security reviewer must check our tenant isolation"), write the text and stage it with `gtt-specialists.sh propose <role> --file <file> --apply`. Never `apply` it and never write `gtt-domain/specialists/`: the person reads what would change in Sonar (Specialists) or with `gtt specialist apply <role>`, and the yes is bound to what they read.
- **Zones of rigor** are declared by the person in a `gtt-specialists` block of `stack.md` (a glob and the reviewers it asks for). A change that touches one needs that reviewer's verdict before the Story closes.
- **A verdict never ratifies.** Approving an Epic, promoting, running and freezing stay the person's, with or without verdicts; the verdicts only show next to them.

## Delivery planning

GTT plans and watches delivery time; it does not launch agents. In `.gtt/docs/delivery.md`.

- Estimate in agent hours plus human decision points; never in weeks of a person.
- While fewer than 3 Stories are measured, the plan is uncalibrated: say it.
- An Epic over its cap is proposed (split, integrate, cut or accept), never decided: `Budget`, `Owner` and `.gtt/delivery.json` are the human's.
- Work only inside the `Touches` of your front; if you need another front's paths, report it.
- A backlog must be sizeable: when you write an Epic or its Stories, give each Epic an `Estimate` (or its Stories theirs) in the same turn. `DLV-NO-PLAN` says when it is not, even if planning was never declared; say it in one line and size the backlog.
- Close in the same turn: when a commit completes a Story, set `Status: Done` and `Closed:` (date and commit) before you go on. `DLV-STALE-STATUS` names the ones left behind.
- One rhythm: read `pace` (`gtt-delivery.sh get`) before you write a plan, status or order, and speak only in it (`days`, or `flow` = agent hours, no "day N"). `DLV-PACE-DRIFT` lists the documents that disagree. Changing the pace is the human's `gtt delivery set --pace`, one place, never a rewrite by hand.
- At the start of a session the context may end with `## Tell the human`: say those lines in one line each in your first report (never every turn) and offer `gtt delivery review`. A plan under the minimum the human set (`DLV-UNDER-TARGET`) is made fuller by you (detail, split and estimate Stories: no approval); a new Epic or a wider scope is a proposal.
- Size is the human's judgement: report it (`gtt-delivery.sh size`), never decide that a project is too big or too small. On `DLV-GROWTH` or `DLV-OVER-TARGET` say it in one line with the numbers and point to `gtt delivery review` (keep, set a cap, one pass, slim down). Cutting or merging an Epic is a proposal (`gtt-propose-change`, form 4), never done on your own.
- Run `.gtt/scripts/gtt-delivery.sh` for the plan, the forecast and the report; never estimate by judgment what it computes. `gtt-domain/delivery-log.jsonl` is written only by `gtt-delivery.sh log`.

## The order of the Epics

What comes next is ONE function, `gtt_backlog.execution_order`, and everything reads it: `gtt-project.sh next-action`, `gtt plan`, `state.md`, Sonar and the specialists. Read it with `bash .gtt/scripts/gtt-order.sh show` (`order.show`). The order is the person's: first what is under way, then an `urgent` Epic, then their list in `gtt-domain/order.md` (a ```` ```gtt-order ```` block of Epic ids), then the rest by priority and by what unblocks others.

- **Never write `gtt-domain/order.md`** and never run `gtt-order.sh set` or `move` (`order.set`): they are the person's act, written only by the engine with their proof, and the hook denies both. `gtt order` with no argument only reads. The file is outside the index, the freeze and the markdown gate, and an update leaves it.
- An Epic is skipped, and the message says why, when it is `Proposed`, depends on an Epic not finished, is blocked, has no ready Story or waits for the person (`why_not`). A Story In Progress keeps its front: another front goes on. A closed Epic is never next. Priorities never move an Epic in the file: `reorder` only orders the Stories inside an Epic.
- With no list and two Epics that could start, the next action says to ask once: `bash .gtt/scripts/gtt-order.sh ask --apply` (`order.ask`). It opens an ordinary ASK of type product with the engine's words and the proposed order; you write no text. The person answers (option 1 writes the whole list and nothing asks again); a stale answer is refused and a new question opens. Until then take the first one and write no list.
- `DLV-ORDER-DEPENDS` (NOTICE, the person's): the list puts an Epic before one it depends on. Say it in one line; the agent keeps skipping the dependent, so nothing breaks.

## The gtt tools

`gtt mcp` is the agent's door to GTT (`claude mcp add gtt -- gtt mcp`, or the MCP configuration of your ADE). Its tools read (`gtt_projects`, `gtt_findings`, `gtt_ready`, `gtt_needs_you`, `gtt_epic`, `gtt_activity`, `gtt_code`, `gtt_queue`) and write your own work, each through an operation the Bootstrap declares for the agent's door (`doors: ["mcp"]` in `.gtt/contract/operations.json`):

| Tool | Does | Instead of |
|---|---|---|
| `gtt_story_set` | writes fields of a Story (Status, Estimate, Implements, Done when, Blocked by, Closed); refuses an Epic and a block that changed since you read it | editing `backlog.md` |
| `gtt_story_add` | adds a Story to an Epic with the next free id | editing `backlog.md` |
| `gtt_ask`, `gtt_decision` | open a question for the person; tell a decision | `gtt-pending.sh ask` and `decide` |
| `gtt_applied` | marks an answer of the person as applied, saying where | `gtt-pending.sh done` |
| `gtt_triage`, `gtt_propose` | add your triage line; register a proposal you drafted | `gtt-inbox.sh triage` and `propose` |
| `gtt_run_plan` | writes, checks and generates a RUN; the answer carries the one command to hand over | `gtt-run.sh new` and a hand-edited plan |
| `gtt_specialist_context`, `gtt_verdicts` | read what a reviewer needs for a Story or Epic (with the sha to record against), and the verdicts already recorded | `gtt-specialists.sh context` and `verdicts` |
| `gtt_verdict_record`, `gtt_specialist_propose` | record what a reviewer found; stage a draft of how a reviewer should work in this project (the person applies it) | `gtt-specialists.sh record` and `propose` |

Prefer them whenever they are connected: the Bootstrap validates what you send with the same rules as the scripts, and each act leaves one line in the activity journal with the door (`mcp`) and your ADE, never its content. Without the server, the scripts and the files are still the way, as ever. No tool answers for the person, records their answer, approves, promotes, runs, undoes or freezes: the catalog offers no such operation to this door, and `gtt-conformance.sh mcp` fails if one appears.

## The proof of a person

A working copy may ask for it (the person runs `bash .gtt/scripts/gtt-human.sh setup`; `status` says whether it does). From then on every act of the person is refused with `requires a person` unless it carries their proof: their passphrase, or a proof that `gtt` or Sonar signs for that one act. You have neither and look for neither: never read, set or run any part of it. When an act answers that, hand it to the person as you hand over any act of theirs, and continue with the work. Without it, the rules are the same as ever: the acts are theirs.

## Simple execution

When the human has to execute something, give them one line saying what it does and one command, never a sequence to assemble.

- **Rehearse before handing over.** `bash .gtt/scripts/gtt-preflight.sh [<set>] [--approve EPIC-n ...]` applies the set and the approvals, in that order, in a throwaway copy and prints what the person's act would be refused for. It writes nothing and approves nothing. `gtt-stage.sh` runs it for a governed set; run it yourself with `--approve` whenever an approval goes with it, or alone. What it says would be refused, you fix before the person sees the command.

- **Several acts at once are one message.** `bash .gtt/scripts/gtt-handoff.sh steps promote:<set> approve:EPIC-n approve:EPIC-m` prints ONE numbered message in the project's language: how many steps, where each is done (the person's terminal, in the project folder; in Claude Code after `!`), what each does and changes, its command, the Sonar card of an approval and a closing «say done». Order them as they must run (a promotion before the approval of the Epic it carries). Show it as it is: the count, the codes and the words are the engine's, and a summary of your own is how «two steps» ends up listing three commands. A single act is `gtt-handoff.sh <act> <arg>`.
- **Threshold.** A governed act (promote, freeze, approve) keeps its own command: `gtt promote <set>`. Anything that changes state, or takes two or more commands, is a run plan. A single read-only command may be given inline.
- **The plan.** `bash .gtt/scripts/gtt-run.sh new <slug> --apply` creates `gtt-domain/run/RUN-NNN-<slug>.md`. Fill in *What it does*, *Why*, *Changes* (`none | environment | data | code`) and the `gtt-run` block (`check:`, `step: <title> | <command>`, `next:`). You write the plan, never the script.
- **Running it.** `gtt run n` runs on the person's own terminal, so a step that asks again (`gtt promote`, `gtt approve`) shows what it
  changes and waits for their answer. An act already done asks nothing: a run that stopped halfway, or whose acts the person ran one by one,
  is simply run again and ends. With no keyboard every human act says it needs a terminal and writes nothing.
- **The script.** `bash .gtt/scripts/gtt-run.sh generate RUN-NNN --apply` makes the script from a fixed template, seals it with the plan's sha256 and reviews it (RUN-01 to RUN-12: no writes to governed paths, no Git history unless `commits: allowed`, no `rm -rf` outside temporary folders, no download piped into a shell; `sudo` and network are warnings; the script must parse, name only files that exist, and, when it changes only code or nothing and every step is a script of the project or a basic file utility, it is rehearsed in a throwaway copy: it must exit 0 and leave `gtt-validate.sh` no worse; any other tool is not rehearsed, and that never blocks). If the review fails, fix the plan and generate again; do not hand it over.
- **The hand-over.** Say exactly the message `generate` prints (`@gtt · To run`, what it does, `gtt run <n>`). `gtt run` lists what is pending.
- **Never** edit a generated script, run `gtt run <n>` or `gtt-run.sh execute` (the hook denies it), or write `gtt-domain/run/done/` or `log.jsonl`. A hand-edited script is refused (RUN-05). The human's run is logged and, when it succeeds, archived in `gtt-domain/run/done/` (the last 20 are kept).

## Why a freeze or a promotion is refused, and what keeps it from failing late

A promotion, an undo, an approval and a freeze are the human's, and each ends in a freeze that must hold. Three things make that dependable:

- **The check before the confirmation is a real rehearsal.** `gtt_act.refuse_before_asking` applies the act in a throwaway copy and runs
  `gtt-freeze.sh --check` there, so a refusal arrives before the person is asked, not after. The copy holds the GTT kit (`.gtt/`, `gtt-domain/`,
  the ADE folders) and links to everything else, so it takes a fraction of a second on a project of gigabytes and an unreadable folder (a
  database volume) cannot switch it off. If no copy can be made at all it says so, and the act is verified as it is applied and put back
  (checked against the saved copies, which stay when anything differs) if the freeze refuses.
- **The freeze and the Markdown gate have one scope.** Working drafts under `gtt-domain/proposals/staged/` and the archive under `withdrawn/`
  are not kit documents; any other domain file that lacks the canonical reference line gets it from the freeze, listed.
- **A human act is not an agent's write.** The act records its window outside the project (`gtt_act.human_act`); the Claude sentinel keeps
  what was written inside that window and still puts back everything else, so an agent command in flight while the human promotes no longer
  reverts the promotion. `gtt-observe.sh check --for-freeze` lists only the observations that hold the freeze.

## Pending events

What waits for the human is one small file per event in `gtt-domain/pending/`, and only that. Normally the folder is empty. Only `.gtt/scripts/gtt-pending.sh` writes it.

- **Settle it yourself first.** (1) If governed context, the design or a project rule settles it, decide and continue. (2) If it is a simple, reversible question, take the simplest option and continue, with no event. (3) Only a decision that is the human's (an account, a key, money, a legal matter, a product matter, a governed file) and that cannot be undone easily becomes an event.
- **Two kinds.** A question (`ASK`) is a decision only the human can take, and it is rare: it is asked only when something cannot continue without the answer (a product or governed question must name the Story or Epic it blocks with `--blocks`; at most 4 are open at once; never the same one twice). Questions reach the human in the chat, never as a pointer to a file: show the open ones as one batch (up to four) by running `bash .gtt/scripts/gtt-pending.sh show` and pasting its output under `@gtt · Needs you (N)`; the event file is the silent record, so do not announce files and mention one only for a proposal or something to review outside the chat. Its form is always the same, exactly as the file reads: `--header` (the topic, up to 24 characters), the question with what the answer closes, `--context` (**what this is about, in plain words, for a person who was not in the session**: at least 40 characters, never a copy of the question; the engine refuses an ASK without it), `--term "b2 = what it is"` for every code, acronym or name a person could not guess (b2, S3, a library, an internal name) that the question, the topic or an option uses and `--context` does not already explain (the engine refuses and names the code), up to 4, `--cite "path#section | the exact words"` (up to 2) when the question comes from a sentence of a governed document or a source (`gtt-domain/context/`, `gtt-domain/adr/`, `docs/sources/`): copy the words exactly, never paraphrase; the engine checks that the file is a project document and that the words are in it, Sonar shows them with a link to the page and the thread receives them (PEN-11 tells you if the document later changes), 2 or 3 `--option "short answer | what I will do if you choose it"` with the recommended one first, and the engine adds the two closing lines (something else, talk about it in the chat) and a fixed `What you do` line that tells the person, in plain words, how to answer and what happens if they do not. `gtt-pending.sh ask --type <account|key|money|legal|product|governed> --question "...?" --why "..." --option "..." --option "..." --recommended N [--blocks STORY-NNN] --apply`. A decision (`DEC`) is something you decided that changes scope, time, cost, security or the design: `gtt-pending.sh decide --affects <scope|time|cost|security|design> --title "..." --what "..." --why "..." --where <path|STORY-NNN|ADR-NNN> --apply`. Every proposal opens with `In plain words:` for the same reason (`gtt-propose-change`). A person reads machine words (`b2`, `S3`, `STORY-467`) without the project in their head: the plain line and the terms are how they understand what they decide. Anything else is not an event: ordinary technical detail goes in the code, an agreement between fronts in the contract, a change of the governed design through `gtt promote`.
- **REV (a review).** A third kind, `REV-NNN`, written only by the inbox engine when a `PROP` (or an ADR draft in the Team profile) needs the human's decision: it shows the level, the route, the hours and the sha of what they accept, with up to 5 options (accept normal / urgent / low, park, reject; for a `non-goal`: close, park, reject the closure). It shares the counter and `gtt answer N k` with ASK and DEC, up to 4 per batch and 16 lines. **It is shown in plain words** (`gtt-pending.sh show`: what the entry is, the level, what is asked, each option with what it does, and how to answer: `«15: 1»` in the chat, 15 being the review and 1 the option; Sonar's buttons are the other way, never the only one): show it as it is and never condense it into a line of codes. It is **never resolved by itself** (no recommended-option timeout, no "no objection" in 7 days) and never blocks work. If the human answers in the chat («15: 1»), record it with `gtt-pending.sh record <n> <answer> --quote "..."`; if they answer something else («15: this is architecture»), triage again and `supersede`. The answer is refused if the entry changed after the REV opened. `gtt answer ok` is only for DEC.
- **One channel, never a document of your own.** A question for the human is never written to a file such as `docs/PREGUNTAS.md`, a table in a report or a list in the chat only: it is an `ASK` event, so it has the same form every time and Sonar shows it with its options. A file of parallel state (questions, board, decisions, tasks) outside `gtt-domain/` is reported as `GTT-SHADOW-STATE`, and you cannot create or edit it; register the open questions in it with `ask` and leave the file as a record.
- **Plain words.** At most 12 lines per file and 120 characters per line; the question is one line ending in «?»; 2 or 3 options, one recommended; the type or `Affects` is one of the list. The engine refuses a file that does not fit: shorten it, split it in two events, or put the detail in the code.
- **The answer is the human's.** They answer in the chat («14: 1», «ok to all»), in the file after `Answer:` or with `gtt answer 14 1`. You never write it. If they answered in the chat, write it down with `gtt-pending.sh record <n> <answer> --quote "<their exact words>" --apply` (`record all ok` for «ok» to every decision); the engine checks the quote against their last 10 messages and refuses anything else. An answer that looks like a key is refused: keys go in `.env.local`. `gtt answer` and `gtt-pending.sh answer` are denied to you.
- **Apply it, cite it, mark it.** When an answer exists, apply it where it belongs (the backlog, the code or a proposal), cite it there, then `gtt-pending.sh done <n> --in <where> --apply`. A decision answered «ok» is marked by the engine. The next session deletes what is marked and the decisions nobody objected to in 7 days; an answered event that is not marked is never deleted. An answer never ratifies the governed design: that stays `gtt promote`.
- **Do not stop.** With no answer, use the recommended option and keep working on everything that does not depend on it.
- **Tell the human once.** If something is pending, end your report with `@gtt · Needs you`: print `bash .gtt/scripts/gtt-pending.sh notice --report` (it prints nothing the second time in a turn). A decision shows as «For your information».
- **Sonar shows the rest; the chat does not repeat it.** `gtt sonar` draws everything that waits for the human (questions with one command per option, Stories that are `Blocked`, Epics to approve) from the files, at no token cost. So: (1) whatever waits for the human is recorded where Sonar reads it, never only in the chat: a decision or a key as an event (`--blocks STORY-NNN` when it holds a Story), a Story that cannot continue as `Blocked` in the backlog; (2) after the batch has been shown once, do not list or tabulate pending items again in later reports: say in one line that `gtt sonar` has them; (3) never build a table of what the human owes in the chat; (4) a decision the human owes is an event the moment it appears, not a line in a later summary: what lives only in the conversation Sonar cannot show and the next session loses; (5) the session context carries a `## Sonar` line: say it once, in your first report, as it reads (it tells where the page is and how many things wait), never again. This changes where the information lives, not who decides: Sonar only copies commands, and the answer stays the human's.

## Domain migration

`gtt update` replaces the Bootstrap package and never touches `gtt-domain/`: it is the project's, not the package's. Most releases
change nothing in what the backlog must carry, and then nothing is asked of anyone. A release that **does** change that structure
declares it in `.gtt/contract/domain.json` (`format_changes`, one row per release); the update tells the Bootstrap which version the
project was on (`domain.check --from`) and only a declared change **after** that version stamps the migration `pending`. Findings
of `gtt-check-backlog.sh` in the project's own backlog are never the trigger: they are work to do, reported by the validators. A
project that began with no Epic is stamped `clean`. GTT then hands you the evaluation as the next action (`gtt-project.sh next-action`:
kind `domain-migration`) and, for a session that was already open, at the person's next message.

It is an **evaluation, never an automatic rewrite**. The order of work, at a cut point and never in the middle of a Story:

1. Run `bash .gtt/scripts/gtt-domain-migrate.sh status`: it names the declared change and lists what the validator finds in this
   backlog. Judge whether this project's Stories need it. If they do not, say so and `gtt-domain-migrate.sh dismiss`.
2. If they might, say what you found in one line and **ask the human** whether they want it done. Do not begin without their answer.
3. Only if they agree: `bash .gtt/scripts/gtt-domain-migrate.sh begin` makes the zip of `gtt-domain/` and `docs/ideas/` under
   `.gtt/local/migrations/` and takes the invariants. Tell the human to keep a copy of the zip somewhere else too (`begin --to DIR`
   makes that copy for them).
4. Rewrite **only Stories** in `gtt-domain/backlog.md`: `Implements:` (the anchors of the design), `Done when:` (an example of the
   design and its executable evidence). Take the text from the Story itself and from the Epic's design; when a fact is missing
   (an anchor that does not exist, evidence nobody wrote), leave it as a gap and ask: never invent it.
5. Never edit an Epic's heading block (Goal, Scope, Out of Scope, `Approved`), never add or remove an Epic, never touch
   `gtt-domain/context/`, `gtt-domain/adr/`, a registered proposal or an idea, never drop a Story and never change a Story's status
   to move it: a migration moves content, not progress. What an Epic needs from the new format is a proposal (`gtt-propose-change`,
   form 4). A frozen design is written only by the change flow; the hooks already refuse it.
6. `bash .gtt/scripts/gtt-domain-migrate.sh verify` proves it: same Epics with the same heading block, no Story lost or changed of status,
   governed files identical, and `check-backlog` passing. `done` runs it and stamps the format. If it refuses, fix it or undo with
   `gtt-domain-migrate.sh restore --apply` (it puts the backlog back; the zip holds everything else).

A migration that was begun and not finished is resumed or undone only after the human is asked; it never blocks ordinary work: say what is
pending and keep going on a Story that is `In Progress`.

## Consultation thread

A business question needs more thinking than a coding agent should spend its context on, and a long conversation that holds the project's context
is the right place for it. So the questions that need thinking go to **one thread per project in Claude web**, and the human works them there.

- **Sonar** carries, at the top of every view, the first message of the thread (summaries of the design, each with its anchor, within the size a
  link carries) and, once the thread exists, a link to it; each open question and each proposal's card has a **Consult in Claude** button that
  copies the question (with its options, the proposal behind a review and what changed in the design since the human's last answer) and opens the
  thread. The person pastes. Nothing is sent by GTT.
- **The thread is a workspace and GTT is the memory.** The decisions, the ADRs and the recorded answers are the authority; when the thread fills,
  Sonar's *First message* starts another from those records.
- **The answer comes back as a block** the thread ends its message with: `Respuesta para GTT:` and one `<number>: <answer>` line per question. The human pastes
  it into the prompt; you run `bash .gtt/scripts/gtt-consult.sh answers --text '<the block>' --apply`, which records each answer through
  `gtt-pending.sh record` (their words are the quote, so it is theirs) and bumps the thread's baseline. Without `--apply` it only says what it would do. An answer to
  a question that is not open is refused, never invented.
- `gtt-consult.sh status | seed | batch [REF] | set URL | clear | seen` are the same pieces from the terminal, and `gtt consult ...` is the CLI's face of them (operations `consult.*`). The CLI's `gtt consult answers` only reads the block and gives the human the `gtt answer N X` command of each line: recording an answer stays the human's act or yours through the script with their words as the quote. The URL is only a Claude web conversation
  (`https://claude.ai/chat/<id>` or `/project/<id>`); the state is the person's own (`.gtt/local/consult.json` and the register `threads.json` in `GTT_HOME`, default `~/.gtt`; never committed). The thread is registered once and remembered for good: a clone, a worktree or a wiped `.gtt/local` adopts it without asking (the project is recognised by its first commit, remote or folder); the latest `set` wins and only `clear` forgets it. Never ask the human for the URL again when `gtt-consult.sh status` shows one. The served page also registers the thread (`consult.set`), records answers (`pending.answer`, one option or free words for an ASK, the thread's reply included) and sends inputs and ideas (`inbox.add`); it never ratifies. What it recorded and you have not taken yet shows in Sonar as *waiting for the agent*: the hook of the human's next message tells you; apply it, mark it (`gtt-pending.sh done`) and triage the ideas at the next cut point.

## Sonar links

A report that says `STORY-783`, `PROP-009` or `REV-011` makes the person look for it. Sonar has a place for each of those and is addressed by
its own address, so `bash .gtt/scripts/gtt-link.sh REF [REF ...]` turns refs into links (one `REF  URL` line each) with one call and nothing
searched or invented:

| Ref | Sonar |
|---|---|
| `EPIC-n`, `STORY-n` | the Backlog (`view=backlog&q=`), searched for it; the Plan no longer carries Epics |
| `PROP-n`, `IDEA-n`, `REV-n` | the Inbox card (a review opens the card of the entry it is about) |
| `ASK-n`, `DEC-n` | the Plan, at what waits for the person (`I need you`) |
| `ADR-n` | Design, the decisions |
| `GAP-n`, `OBS-n`, a finding code (`GOV-…`, `DEF-…`, `DLV-…`, `GTT-…`) | Health, searched for it |

**Sonar is raised only with `gtt sonar`.** The only address you ever give is the one this script prints: the exact one, with its port, of a server
that is running now and says it holds this project (`gtt sonar` runs one per project, so several projects work side by side, each on its own
port). With no such server it prints nothing: say that Sonar is not running and that `gtt sonar` raises it. Never offer a `file://` page, an
address from earlier in the conversation or one built by hand. **A link opens Sonar with the person's session only if their browser already holds it** (it is a session cookie, made only by `gtt sonar`; no code or cookie is ever put in the chat, because the chat is also what you read, and with it you could act as them). Without it the page opens read only on that very card and says the command that reopens it with the session: `gtt sonar --at REF` (the person runs it; it is also what `gtt-pending.sh show` and `gtt-handoff.sh` print when Sonar is not running). So never promise buttons or answers from a link: the answer is always possible in the chat. A ref with no place is left out. Give the link after the thing it points to, on the
same line or the next, and only for what you name: a report is not a table of links. `gtt-pending.sh show` already carries the link of each
open question and review, so show its output as it is.

## Disk and work copies

A full disk stops every agent at once and can corrupt the work in progress, so one rule is in force by default, for every ADE: **at most 3 work copies at a time, work copies and ADE folders under 15 GB, at least 10 GB free.** It is advice with numbers, never a gate: it does not stop ordinary work, it keeps the work from running out of room. The numbers are data (`.gtt/contract/disk.json`); `bash .gtt/scripts/gtt-disk.sh check` computes them from Git (`git worktree list`), so it holds for any ADE, whatever folder it keeps its copies in.

- **Before** creating a work copy (a Git worktree) or launching agents in parallel, run `bash .gtt/scripts/gtt-disk.sh check`. It prints one line when all is well and, when not, what to clean first. With 3 copies open, close a finished one before creating another; over the size or the free-space limit, clean up before going on.
- **When an agent or a Story ends**, its work copy goes: if its changes are already in the base branch and it has nothing uncommitted, `bash .gtt/scripts/gtt-disk.sh prune <path> --apply` removes it (`git worktree remove` and `git worktree prune`) and refuses anything that is not merged and clean, a locked copy or the folder you stand in. If its changes are not merged yet, delete at least its dependencies (`node_modules`). `gtt-disk.sh prune --apply` with no path removes only the copies that have also been idle for 30 minutes; never remove a copy that another agent may be working in.
- **Install dependencies lean.** In a work copy use the frozen, offline install of the package manager (pnpm: `pnpm install --frozen-lockfile --prefer-offline`), with the package store on the same disk as the repository so that it links instead of copying (`check` warns when the pnpm store is on another disk).
- **Nothing heavy inside a work copy.** Database dumps, audio, test data and Playwright reports (`playwright-report`, `test-results`) go to `/tmp` and are deleted when done (`check` lists what it finds).
- **Say it in one line, never ask.** Cleaning up what the rule names is ordinary work: do it and say it in a line. Whatever is not merged and clean is left alone and mentioned, never forced.
- **The person may change the numbers, you may not.** `gtt-disk.sh set` (`--max-copies`, `--max-gb`, `--min-free-gb`, `--off`, `--default`) writes `.gtt/local/disk.json` on that machine, warns and recommends keeping the default; it is denied to you. If the human asks for other limits, tell them the command and that the default is recommended, say what a full disk costs in one line, and keep to the limits in force until they have run it. Where the rule is off (`status` says so) there is nothing to check.

## Agent roles and the evidence boundary

GTT distinguishes four responsibilities. No skill or script may collapse
them into one:

| Role | Does | Never does | This repo's mechanism |
|---|---|---|---|
| Grounding | Retrieves and exposes governed evidence faithfully | Decide architecture | `gtt-bootstrap`, `gtt-audit` reading `gtt-domain/context/`, `gtt-domain/adr/`, `gtt-domain/backlog.md` |
| Reasoning | Analyzes evidence, drafts gtt-domain/proposals/ADRs | Authorize its own draft | `gtt-propose-change`, `gtt-adr`, `gtt-drift-response` |
| Validation | Runs deterministic structural checks | Make an architectural judgment | `.gtt/scripts/gtt-check-*.sh`, `gtt-validate.sh` |
| Observation | Computes what the work did against the frozen governed state and records it | Approve, decide or block without an explicit rule | `.gtt/scripts/gtt-observe.sh` |

The chain is: Sources → Grounding → Evidence Dossier (governed context as
read) → Reasoning → Proposal → Human Decision → Freeze. A reasoning step
must never receive raw sources "for context" in a way that bypasses
grounding — read `.gtt/docs/docs.md` → *Governance model* for the full
rationale. Producing output, of any kind, never grants an agent decision
authority.
