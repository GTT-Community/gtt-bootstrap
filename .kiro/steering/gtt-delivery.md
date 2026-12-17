---
inclusion: auto
name: gtt-delivery
description: Use during THINK, before the freeze, to fill the Delivery Assessment (estimates in agent hours, buy-or-build with dated sources, fronts, the vertical slice, pending decisions); and after the freeze when observation opens a DLV-* signal (an Epic over its cap, a forecast past the deadline, fronts that overlap) to propose a new plan with options and the hours each saves. Proposes only and never decides a Budget, an Owner or the delivery answers.
---

> **Canonical reference:** https://github.com/GTT-Community/gtt-method/blob/main/GTT-CANONICAL-v3.0.md

# GTT delivery

> **Speaking for GTT.** Every message this skill raises to the human opens with `@gtt · <what this is>`
> (e.g. `@gtt · Delivery plan`). The marker says who is speaking; it is never a decision.

GTT knows **what** is built; this skill helps the human see **how long it takes and with how many hands**.
Measuring, calculating the plan and raising signals are scripts (`.gtt/scripts/gtt-delivery.sh`): run them, never
estimate their result by judgment. What is left for you is explaining and proposing. The human decides.

**You never** write `.gtt/delivery.json` (the human's answers, recorded with `gtt-delivery.sh select` only when they
give them), decide a `Budget`, assign an `Owner`, or launch agents. GTT does not orchestrate agents: that is the ADE's job.

Estimate in **agent hours plus human decision points** (`Estimate: 6h + 2 decisions`), never in weeks of a person.
Until three Stories have been measured the plan is *uncalibrated*: say it.

## Before the freeze (THINK)

1. `bash .gtt/scripts/gtt-delivery.sh get` - who builds, fronts, deadline. If `OPEN`, ask (questionnaire 4.7).
2. Fill section 9, *Delivery Assessment*, of the design assessment at the selected THINK Depth:
   - **Estimate per Epic**: Stories foreseen, agent hours, decision points, whether it passes the cap.
   - **Buy or build**: for each generic capability (login, payments, email, files) the cost of building, an integration
     option with `[FUENTE: url, consultado AAAA-MM-DD]`, integration hours, recurring cost, lock-in, clash with
     `constraints.md`. No source means it stays a `[PROPUESTA]`, never a fact. A source older than 90 days is verified again
     before the freeze. Buying is an architecture decision: it needs an ADR (`Build: integrate (ADR-NNN)`).
   - **Fronts**: owner, Epics, `Touches`, dependencies through an interface. Two fronts never share `Touches` unless one
     depends on the other through an interface (I-n) of its design.
   - **Vertical slice**: the first flow that delivers value, and what stays outside it.
   - **Pending decisions**: what is undecided, what each blocks, your recommended option - so the human decides all in one session.
3. Write the Epic fields as suggestions (`Estimate`, `Depends on`, `Lane`, `Touches`, `Build`, `Budget`, and `Origin` when it came from an inbox entry); the human approves them with the Epic. Before the freeze, ideas in the inbox are triaged as `incorporated` into this draft: carry each one in and cite it.
4. Run `bash .gtt/scripts/gtt-delivery.sh plan` and give the human the summary it computes, e.g. "With 3 fronts: ~N h of agent,
   finish X, deadline Y -> does not fit. To fit: integrate identity (-5 Stories), cut EPIC-008 (-4 Stories)". Every lever is a `[PROPUESTA]`.

## Define before you start

Before you mark a Story `In Progress`, read what it still lacks: `bash .gtt/scripts/gtt-findings.sh ready STORY-n --json`
(the session context shows it as `## To define`). Each finding says whose it is (`owner`):

- **`agent`** - yours: define it now and keep going. Fill `Estimate`, `Implements` and `Done when` (an example of the design and
  executable evidence), update a stale `Blocked by` or a note in *Current Focus* / *Next Work* / *Blocked*. Nobody approves a Story.
- **`human`** - a decision of theirs (an `Epic` still `Proposed`, an open GAP, an ASK that blocks it): open one ASK
  (`gtt-pending.sh ask ... --blocks STORY-n`) only if it is not already open, **skip that Story** and take the next one that is ready;
  tell them once which one you skipped and why.
- Mark the Story `In Progress` **before you touch code**. Code that changes for 15 minutes with no Story In Progress is itself a finding.
- The human may paste a line from Sonar ("Define STORY-n before starting it: ... My input: ..."). Their words after `My input:` are
  their input for that gap: put it in the Story (or the design, through the change flow if it changes the design) and go on.

## What comes next: the person's order

`gtt-domain/order.md` is the person's list of Epics, written only by their act (Sonar or `gtt order`); you read it with
`bash .gtt/scripts/gtt-order.sh show` and never write it nor run `set` or `move`. `gtt plan`, the next action and `state.md` follow
the same order: what is under way, an `urgent` Epic, the list, the rest. An Epic that is `Proposed`, depends on one not finished or
waits for the person is skipped and the message says why. With no list and two Epics that could start, ask once with
`bash .gtt/scripts/gtt-order.sh ask --apply` (an ordinary ASK; you write no text) and meanwhile take the first. `DLV-ORDER-DEPENDS`
means the list puts an Epic before its dependency: say it in one line and let the person decide.

## At any time (even if planning was never declared)

`bash .gtt/scripts/gtt-delivery.sh check` and `summary` report three signals with or without a declaration: `DLV-NO-PLAN` (many open
Stories and almost none with an `Estimate`: size the Epics now), `DLV-STALE-STATUS` (a commit already closed a Story still not `Done`: set
`Done` and `Closed`) and `DLV-PACE-DRIFT` (a plan document speaks in another rhythm than `pace`). Say each in one line and fix the part
that is yours (Stories, estimates, plan documents); the pace itself is the human's (`gtt delivery set --pace days|flow`).

`bash .gtt/scripts/gtt-delivery.sh size` reports how big the backlog is as facts (never "too big": the human declares the cap and the growth
that matter). On `DLV-GROWTH` or `DLV-OVER-TARGET` say the numbers in one line and offer `gtt delivery review`: keep it, set a cap, one
pass, make it fuller (`DLV-UNDER-TARGET`: detail, split and estimate: your work), or slim down (levers from `plan`; cutting or merging an Epic is a proposal for the human).

## After the freeze

When observation opens a `DLV-*` signal (`bash .gtt/scripts/gtt-observe.sh backlog`), say it in one line and keep working. For
`GOVERNANCE` signals propose, as a registered PROP (`gtt-inbox.sh propose`, see `gtt-propose-change`), which lever to use (split, integrate, cut, add a front, accept) and how many
hours it saves, from `gtt-delivery.sh plan` and `report`. The human decides in the REV. Work only inside the `Touches` of your front; if you need
another front's paths, report it.

## Origin, Priority and the cut point

An Epic written from an inbox entry carries `**Origin:** PROP-n` (a Story, `- **Origin:** IDEA-n`) and, the Epic, `**Priority:** urgent|normal|low`.
The human sets the priority when answering the REV, or later with `gtt inbox priority REF urgent|normal|low`; you never change it. The engine orders
the backlog by it (`gtt_backlog.py reorder`): an `urgent` Epic goes first among the `Planned` and `Proposed` of its lane, after the `In Progress`;
`normal` goes last; `low` goes last too and `gtt-delivery.sh plan` leaves it out of the estimated date ("no date"). Never move an `In Progress` Epic.
When a REV for an urgent option asks what it displaces, run `gtt-delivery.sh plan` and say which Epic moves and by how many days, or only the hours
when the plan cannot simulate it. Delivery signals and inbox triage share one cut point: at the session start, or when you have no Story of your own
`In Progress`; never interrupt a Story to triage or to propose a plan.
