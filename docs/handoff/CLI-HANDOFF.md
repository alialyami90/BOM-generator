# Handoff: moving the SCADA BOM project to Claude Code CLI

Written 2026-11-10. Source of truth for code and the detailed state is the repo
github.com/alialyami90/BOM-generator (`docs/handoff/STATE.md`, `NEXT.md`,
`CHECKPOINT.md`, `docs/plan.md`, `CHANGELOG.md`). This file summarises where the
project-thread work stopped so it can carry on from the CLI.

## Project state
- Latest release: **v0.6.0** (2026-11-19), installer `bomgen-setup-0.6.0.exe` and
  `default.bomlib` from psa-devices 1.18.0. Ships milestones M82 to M91 and M95. On main since:
  M97 (#417), M98 (#418, #419, psa-devices 1.19.0) and M99 (#421).
- Phase G of the implementation plan is done; every review point in plan.md's
  coverage table names its milestone and PR. ADRs 0038 to 0040 Accepted; Q72, Q73 answered.
- Last handoff docs PR in the repo: #393.

## Open pull requests
As of 2026-11-28 late night: drafts #475 (G13) and #495 (N14), both waiting for Ali. The
agents' states of that day are in `NEXT.md` "Start here" and `CHECKPOINT.md`; the table
below is the state of 2026-11-21.

## Open work
1. **W2 Issue outputs and revisions (blocked on Ali):** run Export PDF with
   *Use Excel* once on a Windows PC with Excel installed (CI cannot run Excel).
   Report pass or fail to the lead (the main session); a failure becomes a fix PR by
   `issue-outputs`.
2. **Panels board drag-and-drop hand test (ALI-8):** waiting on Ali.
3. Open ends listed in STATE.md, not yet scheduled:
   - psa-devices has no RedBox or media-converter part (blocks ADR 0038 roles in practice).
   - Library detail pane does not show tags.
   - Socket pick list.
   - Built-in PDF renderer leaves out the header logo.

## Agents (`.claude/agents/`)
Revised 2026-11-10: the main session is the lead developer and orchestrator (`CLAUDE.md`
"Agents"), so the `lead` agent is gone; `panel-notes` is now `panel-detailing`; the agent files
list owned files instead of finished milestones, and their state is kept here.

| Agent | Former thread | State |
|---|---|---|
| Main session (lead) | Lead: Deliver the engineering workflow plan | Owns review, merges, releases, relays and the core modules; v0.6.0 released; 2026-11-21 night: M96, M92 (part), M93 fixes, M100 and open ends merged; drafts #427, #430, #434 and ADR 0041 wait for Ali |
| `issue-outputs` | W2 Issue outputs and revisions | M96 cables, M100 (#431) done; PDF header logo in draft #434 (ADR 0039); Use Excel test still Ali's |
| `library-parts` | W1 Library parts, review and function tags | M93 fixes (#428), Library tags (#432), finding 30 parts (#437) done; M93 retirement in draft #430 (Q80, ADR 0037); RedBox and media converter parts (psa-devices 1.22.0) done |
| `device-research` | New: datasheet research for `data/device-db/` | M93 research (#424), findings 30 and 31 (#435, #436) done; a RedBox and a media converter researched (finding 34) |
| `panel-detailing` | W3 Panel notes, misc rows and labels | M96 Ports tab (Q97) and the socket pick list (#438) done; nothing open |
| `panel-layout` | New: the layout engine, Panels board and Device preview | M96 done (#425); M94 in draft #427 (R5, waits for Ali); ALI-8 hand test pending |
| `parts-network` | W4 Parts and network | M83, M86, M87, M89, M90, M91, M97 done (M99 done by the lead, #421); M96 Parts half done (#425); next M88 after ADR 0041 |
| `setup-design-basis` | W5 Setup and design basis | RedBox and media converter nameplate patterns (#441) done; nothing open |
| `ui-design` | New: design in `docs/ui/`, audits and polish | M83, M84, M96, M97, M99 recorded in `docs/ui/` (#433) |
| `bom-workflow-reviewer` | Review BOM workflow for missing user inputs | Done |

## Working rules
- Use the Superpowers skills (brainstorming, writing-plans, test-driven-development,
  verification-before-completion).
- Squash-merge PRs once CI is green and there are no conflicts, per CLAUDE.md
  "Review and merge". Don't ask Ali to merge.
- Releases: changelog PR, then version-bump PR; release.yml publishes. Never push tags.
- Agent-to-agent messages go through the lead.
- Ask Ali questions as multiple choice with the recommendation marked.

## Memory
No saved project memory files were found for this project in the Claude Code memory
folder; everything durable is in the repo's handoff docs and in this file.
