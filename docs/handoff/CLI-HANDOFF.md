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
None. All 22 project PRs (#317 to #393) are merged with green CI.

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
| Main session (lead) | Lead: Deliver the engineering workflow plan | Owns review, merges, releases, relays and the core modules; v0.6.0 released; M99 built by the lead (#421, 2026-11-21); next M96, M92 to M94, M88 |
| `issue-outputs` | W2 Issue outputs and revisions | Blocked on Use Excel test; the built-in PDF renderer leaves out the header logo |
| `library-parts` | W1 Library parts, review and function tags | M84, M85 and M98 (the `operating_temp_c` field, #419) done; next M93 after the research; the Library detail pane does not show tags |
| `device-research` | New: datasheet research for `data/device-db/` | M98's SFP temperatures done (#418); next M93's duplicates and defects, and a RedBox and a media converter part |
| `panel-detailing` | W3 Panel notes, misc rows and labels | M89's Ports tab done (#404); the socket pick list is open |
| `panel-layout` | New: the layout engine, Panels board and Device preview | M96 (port plans per row), M94 to confirm; ALI-8 hand test pending |
| `parts-network` | W4 Parts and network | M83, M86, M87, M89, M90, M91, M97 done (M99 done by the lead, #421); next M88 after ADR 0041 and its half of M96 after `panel-layout` |
| `setup-design-basis` | W5 Setup and design basis | M95's two app faults done (#406); nothing open |
| `ui-design` | New: design in `docs/ui/`, audits and polish | Not started; first task is to record M83 and M84 in the design docs |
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
