# GTT Bootstrap — Usage Guide

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

GTT governs the context that guides AI-assisted development. The normal development loop is:

```text
Governance   Context → Decision → Proposal → Human decision → Freeze
Work         Freeze → the ADE works on its own → GTT observes → the work continues
```

The upper line is travelled only when the governed design itself changes -
architecture, a boundary, a constraint, an Epic's goal or scope. Ordinary work
never takes it: once the design is frozen, implementation needs no approval.

## The normal workflow

### 1. Start from governed context

Before making an implementation decision, the agent should read the applicable governed context.

At minimum, this includes the core rules and relevant context files.

The goal is not to load every document into every session. GTT deliberately separates always-needed constraints from context that is required only for a specific task.

### 2. Work on implementation

Routine implementation belongs to the implementation layer.

The agent may modify source code, tests, pipelines, and infrastructure according to the project's rules.

Routine implementation needs no inbox entry.

### 3. Detect an architectural change

If a requested change affects an architectural decision, technology choice, dependency rule, deployment topology, observability design, or another governed decision, do not silently modify the governed map.

Write it in the inbox:

```bash
gtt idea add "<your words>"            # an idea, as free text
gtt change --change "..." --reason "..."   # a request with fields (shortcut for gtt idea add --type solicitud)
gtt adr new "<title>"                    # the architect writes an ADR draft in gtt-domain/adr/drafts/
```

`gtt-domain/change-request.md` is retired. Your text is kept exactly as written; the agent only appends trail lines.

### 4. Propose the change

The agent triages the entry (at the session start, or when it has no Story in progress; a `--now` one right away) and, when the
change needs your decision, registers a proposal (`PROP-NNN` in `gtt-domain/proposals/`) and a `REV` for you. Level `work` becomes a Story with no question.

The proposal should explain:

- current decision
- requested change
- reason
- trigger
- scope
- impact
- risk
- alternatives
- affected architecture-map rows

### 5. Decide

The human reviews the proposal and answers its `REV`: accept (normal, urgent or low priority), park or reject. In the chat («15: 1») or with `gtt answer 15 1`.

Approval is a governance decision, not an implementation detail. The REV is never resolved by itself and never blocks work. `gtt inbox` shows every entry by stage (`new`, `review`, `accepted`, `ratify`, `work`, `closed`, `parked`, `rejected`); `gtt inbox park|reopen|reject|priority REF` are yours.

### 6. Record the decision

The accepted entry becomes a **promotion package** (`gtt-stage.sh ... --origin PROP-n`; after the freeze it is refused without an accepted origin), staged under:

```text
gtt-domain/proposals/
```

— the ADR draft, the full text of every affected file under `gtt-domain/context/`
(including the updated `gtt-domain/context/stack.md`), and an executable script:

```text
gtt-domain/proposals/staged/ADR-NNN-<slug>/
```

The agent never runs it. Review the package, then run it yourself from the
project root:

```bash
bash .gtt/scripts/gtt-promote.sh ADR-NNN-<slug>
```

It asks for a final confirmation, applies every affected file together, and
fails clearly rather than leaving the map half-updated. Only this explicit
human execution actually writes to `gtt-domain/adr/` and `gtt-domain/context/stack.md` —
see the Human Promotion Boundary in `AGENTS.md`.

### 7. Verify

Run the relevant audit/check mechanisms.

The CI gate:

```text
.gtt/scripts/gtt-check-stack.sh
```

must fail when the governed architecture and its map become inconsistent.

---

## The architecture map

`gtt-domain/context/stack.md` provides seven views:

1. stack
2. components
3. deployment
4. observability
5. dependency rules
6. map change log
7. boundaries — where a change in the code means the design may have changed, and how serious it is; watched by `gtt-observe.sh`

Use the map as the first architectural orientation point.

If a stack entry has no ADR in its `Locked by` field, investigate it as an ungoverned decision.

---

## The backlog

`gtt-domain/backlog.md` is the development line: Epics, Stories, current focus, and
next work. It is a planning artifact, not architecture — precedence is
governed context → ADR → backlog → implementation, and a Story never
overrides an architectural decision.

The backlog holds two kinds of entry, governed differently:

- **An Epic is yours to decide.** It is intent and scope: its goal, what it
  includes, where it stops. You approve it (`**Approved:** who — YYYY-MM-DD`)
  and only then does it leave `Proposed`. Adding, removing or materially
  changing one is your decision (`gtt-propose-change`, form 4).
- **A Story is the agent's working plan.** The agent creates, splits,
  rewrites, implements and closes Stories on its own. You approve none of
  them, and a Story is never a gate in front of the work.

You do not keep Stories honest by signing them. GTT does, by observing the
work (next section): if what a Story leads to crosses a boundary of the
design you froze, you hear about it, whatever the Story said.

Work you ask for directly needs no Epic first. When a Story is finished it is
marked `Done` with `Closed` (date, commit or PR, tests passed), and an Epic
is `Completed` only when all its Stories are `Done` or `Cancelled`.

**Which Epic comes next is your order.** `gtt-domain/order.md` holds your list of Epics (set it in Sonar, or with `gtt order` in the
terminal; `gtt order` alone only shows it). The agent follows it after what is already under way and any `urgent` Epic, skips an Epic that is
`Proposed`, depends on one not finished or waits for you (and says so), and never writes the file. With no list and two Epics ready, it asks you once.

Run `.gtt/scripts/gtt-check-backlog.sh` for structural integrity (unique
IDs, valid status values, an approved Epic carries its goal and who approved
it); run `gtt-audit` to reconcile the backlog against what is actually
defined and actually done.

---

## Working: the agent works, GTT observes

Once the design is frozen you are not in the loop of ordinary work. The agent
implements, refactors, tests and commits without asking. Freeze does not stop
the code from changing; it makes the design you approved the authority.

While the agent works, GTT compares the project with that frozen design and
tells you only what matters:

```text
@gtt · Observation
⚠ OBS-0003 WARNING    B-003  package.json#kafkajs
    new dependency `kafkajs`
    guards: Stack at a glance (section 1)
    work continues
```

| Level | What it means for you |
|---|---|
| `NOTICE` | Nothing. It is recorded |
| `WARNING` | You are told once. The work continues |
| `GOVERNANCE` | You are told once. The work continues. Decide before the next freeze |
| `BLOCKING` | The affected operation stopped: a rule you ratified says this must not happen |

What you can do, when you choose to:

```bash
bash .gtt/scripts/gtt-observe.sh backlog                              # what is open
bash .gtt/scripts/gtt-observe.sh accept OBS-0003 --by <you> --apply   # it stands
bash .gtt/scripts/gtt-observe.sh reject OBS-0003 --by <you> --apply   # validation fails until it is gone
bash .gtt/scripts/gtt-observe.sh defer  OBS-0003 --by <you> --apply   # later
```

Accepting an observation does not change the design. If the design itself
must change — the event bus really is part of the architecture now — that is
an inbox entry, an ADR, and then a **new freeze**:
`bash .gtt/scripts/gtt-freeze.sh` records a new baseline and keeps the earlier
one as history. There is no unfreeze.

What GTT watches is what you declared in section 7 of
`gtt-domain/context/stack.md` (`gtt-boundaries`). Keep it short, and keep
`BLOCKING` for what must never happen without a decision.

The first control every agent and every person shares is the Git pre-commit
hook: `bash .gtt/scripts/gtt-git-hook.sh install --apply`. It can be skipped
with `git commit --no-verify`, so the guaranteed layer is CI: run
`gtt-validate.sh` and `gtt-check-stack.sh` on the pull request.

---

## Updating a project: one command

`gtt update` brings the whole suite up. If a newer `gtt` exists it replaces itself first (verified, the previous binary kept as
`gtt.old`) and continues with the Bootstrap that release ships; then it updates this project's Bootstrap, transactionally.
The CLI and the Bootstrap end on the same version.

It also recovers a project that was cloned, moved to another machine or shared: the install ledger is rebuilt from the published
release of the version the project runs (no `--base` needed), files that were deleted come back and files that were moved are
followed. Your own edits to package files are kept (the release's version is saved beside as `.gtt-new`); it never replaces
them without your confirmation.

What it does **not** do is touch `gtt-domain/`: your backlog, context, ADRs and proposals are the project's, not the package's.
What the new validators find in them is reported as findings, never as a reason to stay on the old version, and the update stands.
Most updates ask nothing of it. Only when a release **declares a change in the structure** the backlog must carry does the update tell you,
and then your agent only **evaluates** whether your project needs it and **asks you before changing anything**; it never rewrites on its own.
`gtt update` keeps a zip of `gtt-domain/` outside the project; if you say yes, your agent makes a second zip inside the project
(`gtt-domain-migrate.sh begin`) and rewrites **only Stories**. An Epic's Goal, Scope and `Approved`, anything governed and every Story's
status stay exactly as they were: `gtt-domain-migrate.sh verify` proves it, and `restore` undoes it. **Keep a copy of the zip somewhere
else too** (another disk or the cloud): it is the only thing that survives losing the machine.

You can update while an agent session is open in the project: `gtt update` records that it is your act, so the session's sentinel does not read the new scripts and hooks as the agent's. If an update was cut short anyway and leaves a protection hook that is not what GTT installed, the next `gtt update` puts the release's hook back and keeps the file that was there under `.gtt/local/replaced/`.

```bash
gtt update              # gtt first (if there is a newer one), then this project's Bootstrap
gtt update --no-cli     # only this project's Bootstrap
```

---

## Disk: agents never run you out of space

Agents that work in parallel each get a work copy (a Git worktree) with its own dependencies, and a disk that fills stops
all of them at once. So one rule is in force by default, for every ADE: **at most 3 work copies at a time, work copies and
ADE folders under 15 GB, at least 10 GB free.** The agent runs `bash .gtt/scripts/gtt-disk.sh check` before creating a
work copy or launching agents, removes a finished copy that is already merged (`gtt-disk.sh prune <path> --apply`), installs
dependencies with the frozen, offline install of its package manager, and keeps dumps, audio, test data and test reports
in `/tmp`. It never blocks ordinary work.

The numbers are yours. **Keeping the default is recommended**: a full disk can corrupt the work in progress, and cleaning it
afterwards costs more than the limits ever did. If your machine is big enough to want other numbers:

```bash
bash .gtt/scripts/gtt-disk.sh status                         # the limits in force
bash .gtt/scripts/gtt-disk.sh set --max-copies 5 --apply     # more copies (it warns first)
bash .gtt/scripts/gtt-disk.sh set --max-gb 40 --min-free-gb 30 --apply
bash .gtt/scripts/gtt-disk.sh set --off --apply              # no rule: not recommended
bash .gtt/scripts/gtt-disk.sh set --default --apply          # back to the default
```

It is saved in `.gtt/local/disk.json` on that machine only (never committed), and an agent cannot change it.

---

## Sonar: see everything in one page

GTT Sonar is the visible face of observation. `gtt sonar` generates one HTML page from the project's own state and opens it;
run in a folder that holds your projects (`cd ~/dev && gtt sonar`) it finds every GTT project under it and shows them all, to move between them in the page; nothing to list or register. A project with an older Bootstrap is read with the newer one, without touching it. It is the departures board of an airport:
you see what leaves, what is late and what waits for you, but nothing is launched from the screen.

- **Several projects at once:** run `gtt sonar` inside each one. Each project has **its own Sonar on its own port** (it tries to use the same one every time), reads
  only its own with its own release, and the browser tab says its name. `gtt sonar status` lists the ones running; `gtt sonar stop` closes the one of the project you are
  in and `gtt sonar stop --all` closes them all.
- **Raised only with `gtt sonar`:** the chat gives you a link only when that project's Sonar is running, and it is the exact address with its port. Otherwise it
  tells you to run `gtt sonar`. It never offers a file. The static page is still there when you ask for it (`gtt sonar --static`).
- **Three views:** portfolio (all your projects, and *I need you*: only what holds work back, ordered by the open Stories each item unblocks. That is open questions, Epics with work already built or under way and no approval yet (one batch command when there are several) and promotion sets ready to apply. Epics with no movement wait in a collapsed list), project (what is coming, the flow line per Epic, the Stories by state, the signals) and latest (what Claude, you and GTT did, by day).
- **The Backlog:** the Plan holds the figures, *I need you*, what the agent does now and what comes next in your order; the Epics and their Stories are in the **Backlog** tab (an old `view=plan&q=EPIC-n` address opens the Backlog on the same thing). *View by* document (default), order, front, release or group. By document, each document of your project says its state (not registered, pending, in review, with Epics, finished, reference only) and offers *register*, *hide*, *reference only / to build*, *ask claude* and *read*; in the static page there are the `gtt docs add|use|hide` commands to copy instead. The choice of *view by* is yours and stays in your browser.
- **Read only.** The page does not read or write anything: it is drawn from a snapshot GTT calculated (`gtt-sonar.sh snapshot`). Every act that is yours is a command with a *copy* button; you run it in the terminal.
- **Derived and disposable.** `.gtt/local/sonar.html` and `sonar.json` are outside git; delete them and `gtt sonar` brings them back. The portfolio page lives in `~/.gtt/sonar/index.html`.
- **Almost live.** It is regenerated when the state changes (a hook after a write in `gtt-domain/`, the start of each session and the end of each act of yours) and the page reloads every 5 seconds; a button pauses it.
- **Safe.** No server, no network, no external resource. Everything it shows is escaped and drawn as text, and a Content Security Policy only lets it run its own script.
- **Without the page:** `bash .gtt/scripts/gtt-sonar.sh render` writes it; `bash .gtt/scripts/gtt-sonar.sh snapshot` prints the JSON (schema `sonar.v1`).

### Ideas

An idea is your own words in `docs/ideas/IDEA-NNN.md`. Write one from the page (the box *new idea* builds the command) or with `gtt idea add '<text>'`.
GTT keeps the text exactly as written. Each entry has a stage and a trail of dated lines saying what became of it: triaged, covered by an Epic, turned into a proposal
with a REV, accepted, ratified, in work, closed. Parking (`gtt inbox park`), reopening, rejecting, setting the priority (`gtt inbox priority REF urgent|normal|low`)
and dropping (`gtt idea drop`) are yours. Sonar shows the Inbox panel; `session.md` tells the agent how many entries wait (`Bandeja: n new · n in review · n to ratify`).

### Notes

The **Notes** tab is your notebook for the development: what you want written down before it is an idea you launch. With `gtt sonar` you write the topic, the note and,
if you like, a document of the project or an Epic. There is **one markdown file per topic** in `gtt-domain/notes/`, and `INDEX.md` is generated on save: topic, date of
the last note, *where it stands* (its first line) and the documents you name. You may edit the files with your editor; the index catches up when the next note is saved
(or with `bash .gtt/scripts/gtt-notes.sh index --apply`). **Send to the Inbox** turns a note into an idea and leaves the link in the note.

**The way of a note.** Each note shows where it stands: **Note → Idea → Analysis → Story → Finished**, and whose move it is (*yours* or *the agent's*). On top you
see how many are at each step, and the Inbox card says which note it was born from. The note keeps only `In the Inbox: IDEA-n`; GTT follows the rest and never writes
it: the idea, the proposal that cites it, the Epics and Stories with `Origin:` and their status. *Finished* means its Stories are `Done`. When the way stops (parked,
discarded, already covered, blocked), it says so at that step. `INDEX.md` carries no status: it would go stale.

A note is **not** design, backlog or a decision: it is not triaged or announced to the agent, indexed, validated or frozen, and the agent does not read it unless you
ask. That last part is an instruction to the agent, not a lock. Notes live in the repository: whoever sees it, sees them. The read-only page shows them; writing needs
the editable one (`gtt sonar`).

### Talking to the agent in Sonar

When your project's Bootstrap and your `gtt` offer it, the page has a prompt at the bottom of every view. You write to the agent of your own ADE (Claude Code for now) and see what it says and does as it happens: the tools it uses, the files it touches, and, when it names a question, a Story or an Epic, a live card with its real state, where you answer. If it needs a permission, it asks in the page. "Stop" ends the turn; the conversations are listed and resumable; a line tells you what you did since your last message, with a button to tell the agent now. It is the same agent as in your terminal, with your account and your plan: it loads your `CLAUDE.md`, your settings and the hooks of GTT, and it is not started if those hooks would not run. It never gets your page's cookie, your key or your passphrase. Two agents in one repository step on each other: Sonar says when it sees another one working. The terminal and the prompt of your ADE stay as they are.

**Ratifying in the page.** Approving an Epic, promoting a set, running a plan and adopting an ADR are yours, and in the page they are done only after you have seen what they apply: the button opens the whole dry run (the same text as in the terminal); you type the reference (`EPIC-004`, `RUN-007`...) and, where you ran `gtt-human.sh setup`, your passphrase. What you confirm carries the fingerprint of the text you saw: if what the act would do changed meanwhile, nothing is applied and the page asks you to look again. A click is never enough, and the agent has no door to any of this. Freezing and undoing stay in the terminal.

### Thinking the questions through in Claude web

A business question needs more thinking than a coding agent should spend its context on. Sonar's **top bar** (on every view) is the door to **one conversation
per project in Claude web**, where Claude has the project's context and you think the question through with it:

1. The first time, **Create the thread** copies the first message (summaries of your design, each with its anchor, within the size a link carries; the
   option *or in Claude Desktop* opens it prefilled) and opens Claude. You paste, Claude answers «listo». Copy the URL of that conversation and register it:
   `bash .gtt/scripts/gtt-consult.sh set <URL>`. From then on the bar shows **Open the thread**.
2. Each open question and each proposal's card has **Consult in Claude**; the bar has **Consult the open ones**. They copy the question (its options, the proposal
   behind a review, and what changed in your design since your last answer) and open the thread. You paste.
3. When you decide, the thread ends with a block `Respuesta para GTT:` (one `13: 1` line per question). Paste it into your agent's prompt: it records each answer in your words
   (`gtt-consult.sh answers`) and Sonar shows the question answered.

The thread is a workspace and GTT is the memory: your decisions, the ADRs and the recorded answers are the authority. When the thread fills, **First message** starts another from those records.
Nothing is sent by GTT: you click and you paste. From the served page (`gtt sonar`) you do everything except ratify, without the terminal: **register the thread** in the top bar, **answer** a question with an option or **in your own words**, **bring back the thread's reply** (paste Claude's `Respuesta para GTT:` block: Sonar shows what it understood and records it with one click), write an input or an idea. Each question is a **decision card**, always in the same form: **in plain words** what it is about (written for someone who was not in the session), a short glossary for any code or name (`b2 = Backblaze B2, cloud file storage`), **what you do** (how to answer and what happens if you do not), why it matters, what each option makes the agent do, which one is recommended and what happens if you do not answer. Approving an Epic, promoting, undoing and freezing stay in your terminal. Alerts keep **WARNING** (attend soon) apart from **NOTICE** (informative): two figures, two badges on the Health tab, and in Health the NOTICE rows come after a divider. After each act a bar says **waiting for the agent**: the agent takes it at your next message to Claude Code (GTT tells it by itself); the bar offers a line to paste if you want it taken now.

You register the thread **once**: the URL is kept only on your machine, in `.gtt/local/consult.json` and in your own register (`~/.gtt/threads.json`), so a new clone, a worktree or a cleaned `.gtt/local` does not ask for it again (a project is recognised by its first commit, its remote and its folder). Only `gtt consult clear` forgets it.
The same pieces are in the terminal: `gtt consult` (where things stand), `gtt consult seed`, `gtt consult batch [REF]`, `gtt consult set <URL>`, `gtt consult clear`, `gtt consult seen`
and `gtt consult answers` (reads the block and gives you the `gtt answer N X` command of each line: an answer is yours, so the CLI records nothing).

---

## Protected artifacts (GTTGuard)

Some L3 code deserves a narrower rule than "freely editable": a file,
class, or method a developer has explicitly marked so an agent may read and
propose changes to it, but never modify it autonomously. That is GTTGuard —
a sibling to L0/L1 governance, not part of it.

**Marking something protected** is a normal source edit, not a governed
change: add `@GTTGuard` (Java/Python), `[GTTGuard]` (C#), or `// @GTTGuard`
/ `# @GTTGuard` (comment-based languages), optionally with
`reason="..."`/`source="..."`, immediately above the declaration — or as
the file's first line to protect the whole file. Use the `gtt-guard` skill
for this, then run:

```bash
bash .gtt/scripts/gtt-guard-sync.sh
```

to regenerate `.gtt/protection/registry.yaml` from every marker in source.
The registry is derived, never hand-edited — `gtt-check-protection.sh`
fails the build if it drifts from what the markers actually declare.

**Changing something already protected** goes through `gtt-propose-change`
form 5, not a direct edit. Once you approve the proposal **in
conversation**, the agent implements the change directly and re-syncs the
registry — no ADR, no promotion script. This is deliberately lighter than
the Human Promotion Boundary above: GTTGuard protects L3 code you opted
into protecting, not `gtt-domain/context/` or `gtt-domain/adr/`, and the two promotion
models must never be conflated.

On Claude Code, `.claude/hooks/protect-guard.py` blocks a protected edit in
real time, resolving each protected symbol's current line span live from
disk so an unprotected method next to a protected one stays editable. Kiro,
Codex, and GitHub Copilot have no equivalent real-time block; enforcement
there is `.gtt/scripts/gtt-check-protection.sh` in CI plus an
instruction-plane note, the same honest fallback the two-regime
`gtt-domain/context/`/`gtt-domain/adr/` condition already uses.

---

## Request example (`gtt change`)

A request should communicate intent rather than prescribe an implementation blindly.

Example:

```text
What needs to change?
Replace the current cache technology.

Why?
The current technology no longer meets the agreed operational constraints.

Trigger:
New deployment requirements.

Scope:
Caching layer and related observability.

Impact:
Architecture, deployment, configuration and operational documentation.

Risk:
Migration compatibility and cache invalidation behavior.

Priority:
High.
```

The agent should turn this into a proposal rather than directly editing the architecture map.

---

## Context layers

### L0 — governed context

```text
gtt-domain/context/
```

Contains the current governed understanding of the solution.

### L1 — architecture decisions

```text
gtt-domain/adr/
```

Contains accepted decisions and their rationale.

### L2 — documentation

```text
.gtt/docs/
```

Contains human reference material and methodology documentation.

### L3 — implementation

```text
src/
tests/
pipelines/
IaC/
```

Contains the implementation governed by the upper layers.

---

## Freeze and the two-regime model

GTT distinguishes between:

### Bootstrap regime

Before freeze:

- context can be populated by the bootstrap procedure;
- the design is still being confirmed;
- the context is not yet ratified.

### Governed regime

After:

```text
gtt-domain/.frozen
```

the governed context is protected.

Architectural changes must follow the inbox/proposal/ADR process.

---

## Keeping context useful

Keep the always-loaded context small.

`constraints.md` should contain only constraints that genuinely need to be available continuously.

Put detailed explanations, methodology, migration material, and reference documentation under `.gtt/docs/`.

Do not turn every instruction into a permanently loaded rule.

---

## Tool-specific adapters

GTT provides one adapter per supported ADE. A project installs the adapter of
every ADE its human chose to have participate, with exactly one of them declared
Primary (a workflow identifier that carries no authority) — chosen at bootstrap and
recorded in `.gtt/ade.json`, not by copying files around afterward. Several ADEs may
work in the project at once: the same governed artifacts and the same Human Promotion
Boundary apply to all of them.

- Claude Code uses `.claude/`.
- Kiro uses `.kiro/`.
- Codex uses `AGENTS.md` and applicable configuration, no extra adapter file.
- GitHub Copilot uses `.github/instructions/gtt.instructions.md` plus `AGENTS.md`.

Manage the set with `.gtt/scripts/gtt-ade.sh` (dry run until `--apply`): `state` shows the
Primary and participating ADEs and the health of each integration, `validate` fails when a
participating integration is broken, `install`/`remove`/`set-primary`/`update` change the set,
and `owned` lists exactly the files GTT installed for the ADEs — what a clean or an
`export --clean` may remove, and nothing else. `gtt-domain/session.md` carries the same state,
so any ADE that resumes the project sees it.

**Never remove `AGENTS.md`.**

---

## Operational checklist

Before implementation:

- [ ] Read applicable governed context.
- [ ] Determine whether the task is ordinary work or a change to the governed design.
- [ ] Ordinary work: do it. No Story has to be approved first.
- [ ] A change to the governed design, or a new/changed Epic: write it in the inbox (`gtt idea add`).

During implementation:

- [ ] Keep implementation aligned with governed context.
- [ ] Do not silently modify governed decisions.
- [ ] If a file/class/method carries a `@GTTGuard` marker, use `gtt-propose-change` (form 5) instead of editing it directly.
- [ ] Keep the Story current as you go: it is your working plan, so when something unwritten turns out to be needed, update it and continue - nobody approves it.
- [ ] Update the Story's status and Current Focus as work actually progresses.
- [ ] On finishing, mark the Story `Done` with `Closed` (date, commit or PR, tests passed); mark the Epic `Completed` when all its Stories are.
- [ ] Preserve host-project structure.

Before merge:

- [ ] Confirm required ADRs exist for architectural changes.
- [ ] Confirm the architecture map reflects accepted decisions.
- [ ] Run the stack check.
- [ ] Review the resulting diff.

---

## Guiding principle

> **Context is the Source of Truth.**

GTT does not attempt to make AI incapable of changing software. It establishes a governed boundary around the decisions that define what the software is supposed to be.

### Deployment target: bootstrap repository vs. host project

`readme-gtt.md`, `readme-gtt.es.md`, and `AGENTS.md` stay at the
**project root** — the canonical entry points, read before anything else.
Everything else follows the same scaffold in the bootstrap repository and in any
host project it installs into: the Engine (with Documentation, including this
file) in `.gtt/`, and the governed domain in `gtt-domain/`.


When an agent deploys GTT into a host project, it MUST reorganize the installed workspace so that it matches the GTT scaffold:

```text
/
├── AGENTS.md                     # portable agent contract (ADE discovery file)
├── readme-gtt.md
├── readme-gtt.es.md
├── SOURCE-BRIEF.*                # if a source document existed
│
├── .gtt/                         # GTT-METHOD ENGINE (machinery, derived state, GTT's own documentation)
│   ├── README.md
│   ├── index/
│   ├── protection/
│   ├── ade.json                  #   per-project ADE state: participating, primary, install ledger (installed projects)
│   ├── scaffold/manifest.yaml    #   also the ADE registry (overlays:) and the templates: the Bootstrap owns
│   ├── scaffold/templates/       #   Bootstrap-owned templates (the Initial Design Questionnaire)
│   ├── scripts/
│   ├── session-adapters/
│   └── docs/                     #   GTT's own documentation: index, installation, usage, docs, evidence,
│                                 #   gtt-completion, session-adapter-contract
│
├── gtt-domain/                   # THE DOMAIN GOVERNED BY GTT-METHOD
│   ├── context/                  #   L0 governed context
│   ├── adr/                      #   L1 accepted decisions
│   ├── proposals/                #   governed drafts awaiting a human decision
│   ├── backlog.md
│   ├── session.md                #   derived operational state (never authority)
│   ├── state.md                  #   derived one-page state; versioned, read it first
│   └── .frozen                   #   freeze marker, written by gtt-freeze.sh
│
└── .claude/ | .kiro/ | .github/instructions/ # ADE OVERLAYS - one per participating ADE; exactly one ADE is Primary
```

Every participating ADE's adapter — `.claude/`, `.kiro/`, or `.github/instructions/gtt.instructions.md` — remains at the host-project root. Only the adapters of participating ADEs are installed.

The agent must preserve existing host-project files, must not silently overwrite conflicts, and must not run the freeze step automatically. Human review and confirmation precede freezing.
