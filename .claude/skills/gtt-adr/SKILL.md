---
name: gtt-adr
description: Draft an Architecture Decision Record — and its promotion package — for a change the Solution Designer has already approved, or package an ADR the architect wrote in gtt-domain/adr/drafts/. Use when the user says a proposal is approved (a PROP in stage accepted), asks to record or document a decision, asks to write an ADR, or asks to update the ADR index. Do not use for proposing changes that are not yet approved.
---

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

# Draft an ADR and its promotion package

> **Speaking for GTT.** Every message this skill raises to the human — a
> question, a confirmation, a proposal, a finding, a request for
> authorization, a report — opens with `@gtt · <what this is>`
> (e.g. `@gtt · Authorization required`). The marker says who is speaking; it is never a decision.

Only draft an ADR for a decision a human has explicitly approved. If approval is
unclear, ask. An ADR records a decision that was made — it is not a place to
argue for one.

`gtt-domain/adr/` and `gtt-domain/context/` are write-protected. You never write into them
directly. Instead you stage a complete **promotion package** under
`gtt-domain/proposals/` — the ADR draft, the full text of every affected context
file, and an executable script — and the human runs the script. This is the
Human Promotion Boundary (`AGENTS.md`): you prepare, they promote. Generating
this package is not itself approval, and approving one change never carries
over to the next.

If a proposal for this change exists in `gtt-domain/proposals/` (`PROP-NNN-<slug>.md`), base the ADR on it
rather than restating the reasoning from scratch. After the freeze, the human's acceptance is a REV answered
(`gtt inbox show PROP-n` must say `accepted`); `gtt-stage.sh` refuses to stage a set that touches
`gtt-domain/context/` or `gtt-domain/adr/` without `--origin REF` of an entry in `accepted`.

## Two sources of an ADR

- **You draft it (R4)**, from an accepted PROP: the rest of this skill. The ADR carries `- Origin: PROP-n`.
- **The architect wrote it (F4/F5)**: `gtt adr new "<title>"` created `gtt-domain/adr/drafts/IDEA-NNN-<slug>.md`
  from `ADR-TEMPLATE.md` (`Tipo: adr`, `Nivel: arquitectura`), or the human adopted a hand-written file with
  `gtt adr adopt`. You can read it but never write it. When it is complete (no `<...>` markers, Context, Decision and
  Consequences filled in) GTT moves it to `accepted` by itself: the architect already decided, so there is no REV
  (in the Team profile a draft by someone who is not the `architecture` role gets a REV first). Package it
  **as written**: copy the text unchanged as `ADR-NNN-<slug>.md` (with `- Origin: IDEA-NNN`), add the stack map
  delta, the change log row and the full affected context files, plus a "Clashes" section if it contradicts another
  ADR, a constraint or the code. Never touch the decision. If the architect edits the draft after you staged, GTT
  reports `Paquete: desactualizado` and you redo the package.

## First: does this change need an ADR?

An ADR is for architecture only. Apply the rule before drafting anything - it is deterministic:

- The change touches `architecture.md` or `constraints.md`, sections 1 to 5 or 7 of `stack.md`, or a
  `BLOCKING` gap → it is **architectural**: draft the ADR, as below.
- It touches only an Epic's design (`gtt-domain/context/design/`), `glossary.md`, `solution-vision.md` or
  another detail → it is a **specification change**: stage the set **without an ADR**
  (`bash .gtt/scripts/gtt-stage.sh <name> --origin PROP-n --reason "…" <draft>=<destination> …`) and say so in one line. The
  promotion records it as `CHANGE-<date>-<name>` in the map change log and takes the new freeze in the
  same confirmation.

You may still propose an ADR for a specification change that had real alternatives; the human chooses.

An Autonomy Profile change (form 7 of `gtt-propose-change`) is recorded with an ADR that carries the exact line
`Autonomy Profile: <current> -> <proposed>`; `profile set --adr` verifies it.

## Numbering

Take the number from `bash .gtt/scripts/gtt-project.sh next-id --kind adr` - deterministic, and it never
reuses a retired id. Do not ask the human which number to use; they see it when they review the package.
Target filename: `ADR-NNN-short-kebab-title.md`. Write the draft itself to
`gtt-domain/proposals/ADR-DRAFT-short-kebab-title.md` — never into `gtt-domain/adr/`.

## Template

```markdown
# ADR-NNN — <Title>

- Status: Accepted
- Date: YYYY-MM-DD
- Approved by: <Solution Designer>
- Supersedes: <ADR-NNN, or none>
- Origin: <PROP-NNN or IDEA-NNN that led here>

## Context

What forced this decision. The constraint, the problem, the trigger. Written so
that someone reading it in a year understands the situation without asking.

## Decision

The decision, stated in one or two sentences, in the active voice.

## Alternatives considered

| Option | Why it lost |
|---|---|

## Consequences

What this makes easy. What this makes hard. What is now locked in.

## Risks

What could make this decision wrong later, and what signal would reveal it.

## Stack map delta

The exact rows this decision changes in `gtt-domain/context/stack.md`, as before/after
pairs. Write `No change to the map` only if that is literally true.

| Section | Row | Before | After |
|---|---|---|---|

Plus the line to append to the map change log:

| YYYY-MM-DD | ADR-NNN | <what changed> |

## Affected context

Which other files under `gtt-domain/context/` this decision changes, and how —
staged as full drafts alongside the ADR (see *Stage the affected context
files* below). The Solution Designer runs the script that applies them; you
do not edit them directly.
```

## After drafting

An ADR without a stack map delta is incomplete. `gtt-domain/context/stack.md` is the
one artifact everyone reads to understand the system; a decision recorded in an
ADR but absent from the map is invisible in practice.

## Stage the affected context files

For every file the ADR's *Affected context* section names — `stack.md` always,
plus any others — write the file's **full new content**, not a diff, to
`gtt-domain/proposals/context-<basename>.md` (for example
`gtt-domain/proposals/context-stack.md`). The promotion will copy each one
straight over its target, so the staged draft must be the complete file exactly
as it should read after promotion, changelog row included.

## Stage the promotion set

Never write an application script by hand. Stage the ADR draft and every affected
context file as one set, named after the ADR:

```bash
bash .gtt/scripts/gtt-stage.sh ADR-NNN-<slug> --origin PROP-n|IDEA-n --reason "<what the decision changes, one line>" \
  gtt-domain/proposals/ADR-DRAFT-<slug>.md=gtt-domain/adr/ADR-NNN-<slug>.md \
  gtt-domain/proposals/context-stack.md=gtt-domain/context/stack.md
```

The person who applies the set reads a topic and what it is about in their words, never your `--reason`. With
`--origin PROP-n` both come from the proposal (its title and `In plain words`). With `--origin IDEA-n` or no origin add
`--topic "<what it is about>"` and `--plain "<what changes and why, for someone who was not in the session>"`;
without them nothing is staged.

One `source=destination` pair per file. The command copies them into
`gtt-domain/proposals/staged/ADR-NNN-<slug>/` and records what each destination
looked like, so the promotion refuses to run if one changes in the meantime. You
may delete the drafts once they are staged. You never run the promotion.

## Tell the user

Run `bash .gtt/scripts/gtt-handoff.sh promote ADR-NNN-<slug>` and show its output, nothing more.

The promotion shows the reason, the files and the diff before it asks for `apply`,
applies everything or nothing, prints its undo and validates the result. A governed
change is then completed by a new freeze, which is also the human's. Packaging adds a `Paquete:` line to the
entry; the promotion adds `Ratificada:` by itself. If the decision brings derived work, write it as Stories (or
an Epic) with `Origin: PROP-n`/`IDEA-n`; with none, the entry closes as done.
