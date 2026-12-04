---
inclusion: auto
name: gtt-specialists
description: Use when a Story is about to start or is finished, before approving a plan, a design, a proposal or an Epic, and before a release - to call the right specialist (designer, tester, inspector, challenger, architecture reviewer, security) and record its verdict. Also when the person asks to see or adjust how a reviewer works.
---

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

# GTT specialists

A specialist is a reviewer that looks at the work from one angle and hands back a verdict. It is a subagent in your ADE
(`gtt-inspector`, `gtt-security`, ...), generated from one text for every ADE. **A verdict is an assertion: it never
ratifies anything.** The person decides; a verdict is what they see when they do.

Ordinary work needs no approval. Call a specialist where this table says, never "just in case":

| When | Who | What you give it |
|---|---|---|
| Before a Story starts (the next 5 of each front) | `gtt-designer`; it may run apart while another Story is built | the output of `context designer` |
| Before the Story's code, to write its tests first | `gtt-tester` (the only one that writes, and only tests) | `context tester STORY-n` |
| The Story is done, before the commit | `gtt-inspector`, a reviewer other than you | `context inspector STORY-n` |
| The work touches a rigor zone | the specialist the zone names (`security`, `arch-reviewer`) | `context <role> STORY-n` |
| A plan, design, PROP or Epic is about to be approved | `gtt-challenger`, and `gtt-arch-reviewer` if it touches modules | `context <role> REF` |
| Before a release | `gtt-security` | `context security` |

## How, in four steps

1. **Is it needed?** `bash .gtt/scripts/gtt-specialists.sh need <role> <REF>`. It answers `run`, `current` (the work has not changed
   since a verdict: use that one, do not run it again) or `ask-the-person` (two stops in a row: it is the person's decision, not a third round).
2. **Give it its context.** `bash .gtt/scripts/gtt-specialists.sh context <role> <REF>` is everything GTT knows for that work, each piece with
   `file:line` and `empty` where GTT has nothing. Pass it in the message you send the subagent. Do not add documents of your own: more context is more cost.
3. **Let it work.** It ends its report with three lines: `VERDICT: <word>`, `FINDINGS: <n>`, `SHA: <sha>`.
4. **Record it.** `bash .gtt/scripts/gtt-specialists.sh record <role> <REF> --report-file <file> --apply` (or `--verdict`, `--sha`, `--findings`).
   If the work changed while it was reviewing, the record is refused as STALE: review again. Never write `gtt-domain/verdicts.jsonl` yourself:
   it is a chain, and a hand edit breaks it.

What it raises leaves its report like any other finding: questions for the person as an ASK (`gtt-pending.sh ask`), design changes as a PROP
(`gtt-inbox.sh propose`), gaps in a Story as a fix of the Story.

## Closing a Story

In the Medium, Hard and Team profiles `story.set Status: Done` is refused until the inspector approved the work **as it is now**
(and, if the Story touches a rigor zone, the specialist the zone names). The refusal says what lacks, in one line. In Light it only warns.
A "stop" verdict is not a pass: fix what it found and ask again. After two stops in a row, do not run a third: tell the person.
Only the person can close a Story anyway, with a reason (`gtt-specialists.sh override`, a human act).

## Rigor zones and test commands

They live in a fenced block in `gtt-domain/context/stack.md`, which is governed (the person changes it through the change flow):

````
```gtt-specialists
security | src/auth/** | security
data | src/db/migrations/** | arch-reviewer,security
command | tests | pytest -q
```
````

## When the person wants to see or change a specialist

Sonar shows them (Specialists) with their verdicts. To adjust one for this project, the person asks you in Sonar: read it with
`gtt-specialists.sh show <role>`, write the project's rules into a draft and stage it with `gtt-specialists.sh propose <role> --file <draft> --apply`.
The draft can add rules, narrow what the role may do, change its level or turn it off; it can never let a reviewer do more than the contract allows.
You never apply it: the person reads the change in Sonar and applies it.

## You never

- run `gtt-specialists.sh apply` or `override`, or write `gtt-domain/specialists/*` yourself: they are the person's;
- edit a generated file (`.claude/agents/gtt-*.md` and the other ADEs'): `gtt-specialists.sh build` rewrites them from the base text and the project's layer;
- call a verdict an approval: it is a fact the person sees, not their yes.
