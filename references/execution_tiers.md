# Execution Tiers: Capability-Aware Compilation

Humans record workflows with a mouse because pointing and clicking is intuitive.
Agents should **not** blindly replay mouse clicks when a faster, more reliable
interface produces the exact same outcome.

Always compile each logical step to the **lowest-numbered (most reliable) tier**
supported by the user's target Agent environment.

## The 4-Tier Execution Ladder

### Tier 1 (Preferred) — CLI, Script, API, or MCP
Use whenever the outcome can be reached programmatically without touching GUI
pixels. Works on **every** coding agent regardless of Computer Use support.

- Local file organization, renaming, archiving, format conversion -> Shell or
  Python script
- Text extraction, Markdown/JSON/CSV transformation -> Python script
- Git / GitHub / cloud / deployment / SaaS actions with CLIs or installed MCP
  tools -> CLI command, REST API call, or MCP tool invocation
- Simple static web fetches -> `curl` / HTTP client / fetch tool

### Tier 2 — Browser Automation (Semantic DOM)
Use for web apps that lack a public API or MCP server, or that require the
user's interactive browser session.

- Navigate directly by URL rather than clicking bookmarks or typing in the
  address bar.
- Target elements by **semantic role, label, text, or stable attributes**
  (e.g. *"Click the button labeled 'Export CSV'"*), never by raw screen
  coordinates.
- Prefer browser/Playwright/DevTools tools when available.

### Tier 3 — OS Automation (Headless / Accessibility)
Use for native desktop apps that expose scripting or keyboard automation
without needing visual screen clicking.

- macOS: `osascript` (AppleScript / JXA), Shortcuts (`shortcuts run`), `open`,
  `pbcopy` / `pbpaste`, standard menu shortcuts.
- Windows: PowerShell, `Start-Process`, UI Automation scripts.
- Linux: `xdg-open`, `xdotool` (window-class/shortcut oriented, not blind coordinates).

### Tier 4 (Fallback) — Vision / Computer Use GUI
Use **only** when a step targets a closed native/legacy desktop application with
no usable CLI, API, MCP, DOM, or scripting bridge.

- Never emit hardcoded pixel coordinates (window positions and DPI change).
- Always specify:
  1. **Target visual landmark** (e.g. *"the 'Generate Report' button in the bottom-right footer of the Export dialog"*).
  2. **Post-action verification** (e.g. *"confirm the progress modal closes and a timestamped PDF appears in `~/Downloads`"*).

---

## Graceful Degradation: `HUMAN CHECKPOINT`

Not every Agent environment has Computer Use enabled. If a workflow contains a
Tier 4 GUI step and the target Agent **cannot** control the desktop GUI:

1. Do **not** fail compilation or generate fake shell commands.
2. Flag the step clearly in the Stage 4 HITL review so the user knows it needs
   a manual click unless they run it in a Computer Use agent.
3. Wrap the step in a **Human Checkpoint** block in the generated `SKILL.md`:

```markdown
> **HUMAN CHECKPOINT (Manual Step)**
> Current environment lacks GUI control for `<App Name>`.
> 1. Ask the user to complete: <clear, concise instruction>.
> 2. Wait for the user to confirm completion (or detect the expected output file).
> 3. Verify `<post-condition>` and continue automatically with Step N+1.
```

This keeps the workflow valuable even when 80% is automated via Tier 1/2
scripts and 20% requires one quick human click.

---

## Common GUI-to-Automation Translation Table

| What the Human Did on Screen | Compiled Best-Practice Tier |
| :--- | :--- |
| Opened Finder, created folders, moved/renamed files | **Tier 1:** Shell / Python script |
| Selected table rows, copied to spreadsheet, formatted columns | **Tier 1:** Python CSV/JSON script (or MCP if Google Sheets) |
| Clicked through GitHub / Notion / Vercel / Figma UI | **Tier 1:** CLI (`gh`), REST API, or installed MCP server |
| Opened a web page, searched, copied article text, pasted to `.md` | **Tier 1/2:** Fetch or browser automation + Python Markdown formatter |
| Filled a web form on a logged-in SaaS portal (no API) | **Tier 2:** Browser automation with semantic DOM labels |
| Switched apps, pasted into Apple Notes / Mail draft | **Tier 3:** macOS `osascript` / Shortcuts |
| Clicked buttons in a closed desktop app (WeChat, legacy ERP) | **Tier 4:** Computer Use landmark step, or `HUMAN CHECKPOINT` |
| Clicked "Send", "Delete", "Publish", or "Pay" | **Any Tier + Safety Gate:** Pause and ask user confirmation first |
