# SCADA BOM: start here

This folder is set up for Claude Code CLI work on
[BOM-generator](https://github.com/alialyami90/BOM-generator).

- Full handoff: [docs/handoff/CLI-HANDOFF.md](docs/handoff/CLI-HANDOFF.md)
- Agents: `.claude/agents/` (issue-outputs, library-parts, device-research,
  panel-detailing, panel-layout, parts-network, setup-design-basis, ui-design,
  bom-workflow-reviewer). The main session is the lead (`CLAUDE.md` "Agents").

**Now (2026-11-19, paused):** v0.6.0 released; M97 and M98 merged since, not released; no
open PRs. Next: M99 (the SFP pick reads `operating_temp_c`), after Ali accepts ADR 0042. For Ali:
install v0.6.0, import its `default.bomlib` and check M82–M91 on screen; PDF export with
*Use Excel* and the drag-and-drop hand test (ALI-8) are still open.
