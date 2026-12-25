---
name: watch-once
description: >-
  Compiles a screen recording (.mov, .mp4, .mkv, .webm, with optional voice
  narration) of a manual computer task into a reusable, automated Agent Skill
  (SKILL.md plus optional helper scripts). Use this skill when the user shares a
  screen recording or demo video and wants the agent to learn the workflow once,
  turn it into a repeatable SOP or skill, or invokes "watch-once". Prioritizes
  reliable CLI, API, MCP, script, and browser automation over fragile GUI clicks.
---

# WatchOnce

Turn a one-time screen recording into a durable, reusable Agent Skill:
**do it once manually, and let your Agent run it reliably forever — automating any task you have done.**

> **Path convention:** All `./` paths below are relative to the directory
> containing this `SKILL.md` file (the WatchOnce package root). Resolve them
> relative to this file when running commands or reading references.

## Workflow Overview

Execute these five stages **in order**. Do **not** skip Stage 4 (HITL Review)
and do **not** write any target skill files before the user confirms the plan.

1. **Ingest & Environment Check**
2. **Extract Keyframes & Narration**
3. **Semantic Distillation & Capability-Aware Upgrade**
4. **Mandatory Human-in-the-Loop (HITL) Review**
5. **Mint Target Skill, Clean Up & Dry-Run Verification**

---

## Stage 1: Ingest & Environment Check

1. Confirm the user provided a valid local path to a screen recording
   (`.mov`, `.mp4`, `.mkv`, or `.webm`). If the file does not exist or is
   unreadable, ask the user for the exact path and stop.
2. Check whether `ffmpeg` and `ffprobe` are available (the extraction script
   also validates this automatically).
   - If missing, show the platform install command:
     - macOS: `brew install ffmpeg`
     - Ubuntu/Debian: `sudo apt update && sudo apt install -y ffmpeg`
     - Windows: `winget install Gyan.FFmpeg`
   - Offer to install it after user confirmation.
3. Optional: If the user gave extra context in chat (goal, variable names,
   target folder, constraints), record it — user instructions override visual
   guesses.

## Stage 2: Extract Keyframes & Narration

Run the bundled zero-dependency extractor into a **temporary** directory (do
not pollute the user's target repository with screenshots):

```bash
python3 ./scripts/extract_frames.py "<video_path>" --out "<tmp_dir>"
```

Useful optional flags:
- `--max-frames 36` — adjust keyframe budget for longer recordings.
- `--scan-fps 2.0` — override auto scan rate (`0` = auto).
- `--local-threshold 0.03` — lower if tiny UI toggles were missed.
- `--transcribe` — run local `whisper` CLI on `narration.mp3` if installed.
- `--no-audio` — skip audio extraction if the user prefers not to process audio.

For `<tmp_dir>`, prefer `.watch-once-tmp/<video_stem>` inside a scratch/temp
directory (for example `/tmp/watch-once-<video_stem>` on macOS/Linux) so no
sensitive screenshots land inside a git repo.

The script prints a JSON summary containing paths to:
- `manifest.json` — video metadata, timestamps, trigger reasons, and `change_bbox`
- `contact_sheet.jpg` — grid overview of all extracted keyframes
- `frames/*.jpg` — full-resolution keyframe snapshots (up to `1440px` wide)
- `narration.mp3` — compact mono narration audio (when source video has audio)
- `transcript.txt` — optional offline transcript (when `--transcribe` + `whisper` succeed)

## Stage 3: Semantic Distillation & Capability-Aware Upgrade

Read these two reference guides before analyzing the extracted artifacts:
- [analysis_rubric.md](./references/analysis_rubric.md) — reading order, noise
  filtering, action coalescing, narration alignment, and secret redaction.
- [execution_tiers.md](./references/execution_tiers.md) — the 4-tier
  capability-aware execution ladder and `HUMAN CHECKPOINT` fallback pattern.

Then:
1. Read `manifest.json` and view `contact_sheet.jpg` first to map the whole
   workflow timeline.
2. If `transcript.txt` exists, read it; otherwise if `narration.mp3` exists and
   your runtime supports audio inspection, listen to it alongside the timeline.
   Spoken explanations of rules or variables take precedence over literal
   on-screen example values.
3. Inspect targeted `frames/*.jpg` snapshots for every meaningful state
   transition. Use each frame's `change_bbox` (`[x, y, w, h]`, normalized `0–1`)
   to focus on small UI updates such as dropdowns, form inputs, or toggles.
4. Filter out noise (cursor wiggles, typos + backspaces, accidental tab detours,
   loading spinners, transient notifications). Keep a list of dropped actions so
   the user can restore any step in Stage 4.
5. **Redact all sensitive data**: never copy passwords, API keys, OTP codes,
   session cookies, tokens, card numbers, or private personal info into the
   generated skill. Replace them with environment variables or runtime inputs.
6. **Upgrade every step to the highest reliable execution tier** available to
   the user's Agent:
   - **Tier 1 (Preferred):** CLI / Shell / Python script / API / installed MCP
   - **Tier 2:** Browser automation with semantic DOM selectors (no pixel coordinates)
   - **Tier 3:** OS automation (`osascript` / AppleScript / Shortcuts / hotkeys / PowerShell)
   - **Tier 4 (Fallback):** Vision / Computer Use GUI steps with visual landmarks and
     post-action verification — or a `HUMAN CHECKPOINT` pause if the current
     Agent lacks Computer Use.

## Stage 4: Mandatory Human-in-the-Loop (HITL) Review

Before writing **any** target skill files, present a concise, structured review
and wait for explicit user approval:

1. **Proposed Skill Name & Goal** — kebab-case `name` and one-sentence summary.
2. **Execution Tier Strategy** — explicitly show which GUI actions from the
   recording were upgraded to CLI / script / API / MCP / browser tools, and flag
   any step requiring Computer Use or a `HUMAN CHECKPOINT`.
3. **Distilled Steps** — numbered list with source timestamps (e.g. `00:04–00:12`),
   intended action, chosen execution tier, and verification assertion.
4. **Filtered Noise** — actions removed during cleanup so the user can catch
   false drops.
5. **Parameterization Table** — observed literal values mapped to reusable
   variable names vs. fixed constants (and redacted secrets → env vars).
6. **Safety & Confirmation Gates** — list any irreversible or external side
   effects (sending messages/emails, deleting files, publishing, payments) that
   will pause for explicit user confirmation at runtime.
7. **Destination Directory** — confirm where to save the new skill:
   - Global Antigravity: `~/.gemini/config/skills/<name>/`
   - Project Antigravity: `.agents/skills/<name>/`
   - Global Claude Code: `~/.claude/skills/<name>/`
   - Global Cursor: `~/.cursor/skills/<name>/`
   - Or a custom path specified by the user.

Revise the plan if the user edits steps, variables, tiers, or safety gates.

## Stage 5: Mint Target Skill, Clean Up & Dry-Run Verification

Only after explicit user approval:

1. Read [skill_template.md](./templates/skill_template.md) and write
   `<destination>/<name>/SKILL.md` following its exact structure.
2. When deterministic data, file, or text steps are cleaner in code, also
   create lightweight helper script(s) under `<destination>/<name>/scripts/`
   using standard library tools where possible, and reference them via relative
   paths (`./scripts/...`).
3. Verify the generated package:
   - Frontmatter has valid lowercase kebab-case `name` and a crisp trigger
     `description`.
   - Every relative link inside the generated `SKILL.md` resolves to an existing
     file.
   - No hardcoded secrets, cookies, passwords, or machine-specific temp paths
     remain.
4. **Privacy Cleanup:** Prompt the user to delete `<tmp_dir>` (which contains
   extracted screenshots and narration audio) and remove it once confirmed.
5. **Dry-Run Verification:** Offer to run a safe dry-run (read-only or sandboxed
   sample input, pausing before any destructive/external action) to verify the
   new skill executes end-to-end.
