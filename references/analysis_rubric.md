# Analysis Rubric: Reading Frames, Filtering Noise & Redacting Secrets

Use this guide during **Stage 3 (Semantic Distillation)** of WatchOnce.

## 1. Reading Order (Context-Efficient Inspection)

Avoid opening every extracted frame blindly on long recordings. Follow this
three-pass order:

1. **Manifest first (`manifest.json`)**: Read `video_metadata` (duration,
   resolution, `has_audio`), `audio` paths, and the frame index table
   (`timestamp_fmt`, `reason`, `global_diff`, `max_tile_diff`, `change_bbox`).
2. **Overview second (`contact_sheet.jpg`)**: View the grid image to see the
   entire narrative arc, identify repeated sections, spot app switches, and
   mark which frames represent major state transitions.
3. **Narration third (`transcript.txt` or `narration.mp3`)**: Review spoken
   context alongside timestamps before finalizing intent.
4. **Targeted full-res frames (`frames/frame_*.jpg`)**: Inspect the high-res
   frames for every distinct step, especially when reading small text, URLs,
   filenames, menu labels, or form fields. When `change_bbox` is smaller than
   `[0, 0, 1, 1]`, inspect that normalized region (`[x, y, w, h]`) first to see
   what changed.

## 2. Noise Filtering Rules

Screen recordings naturally contain human overhead. Remove these unless
narration explicitly says they are meaningful:

| Noise Pattern | How to Spot It | Action |
| :--- | :--- | :--- |
| Cursor wiggle / idle hover | Small repeated local diffs with no resulting state change | Drop |
| Typos & backspaces | Text grows, shrinks, and ends cleanly in the same input field | Coalesce to final intended text |
| Accidental tab / window detour | Brief switch to chat/calendar/finder with no data copied out | Drop (note in Filtered Noise list) |
| Loading spinners / skeletons | Transitional frames between click and settled destination page | Keep only the settled destination frame |
| OS notifications / popups | Banner briefly appears in top-right and vanishes or is dismissed | Drop unless dismissing an app modal is part of the workflow |
| Repeated clicks on same button | Identical retries caused by lag | Coalesce into one step (+ optional retry note) |

Always list dropped actions concisely in the Stage 4 HITL review so the user
can restore anything that was actually intentional.

## 3. Action Coalescing & Intent Generalization

Never describe raw mechanics when a higher-level intent is clear:

- Multiple typing frames (`"h"`, `"he"`, `"hello"`) -> *"Enter `{search_query}`
  in the search bar."*
- Multiple scroll frames down a long page -> *"Locate the `{section_name}`
  section."*
- Right-click -> New Folder -> Type name -> Enter -> *"Ensure directory
  `{output_dir}` exists."*
- Dragging a file into another window -> *"Move or pass `{input_file}` to
  `{destination}`."*

For every kept step, record:
- **Source timestamp(s)** from `manifest.json` (e.g. `00:08–00:14`)
- **Business intent** (what outcome must hold)
- **Verification assertion** (how the agent confirms the step succeeded before
  moving on)

## 4. Narration Alignment

When voice narration conflicts with literal pixels:
- Spoken **generalization rules** beat literal examples (e.g., *"I picked March
  here, but normally use last month"* -> parameter `{target_month}`, default
  previous calendar month).
- Spoken **conditional rules** must become explicit branches (e.g., *"If this
  popup shows up, click Skip"* -> add to Error Handling / step branch).
- Spoken **safety boundaries** must become confirmation gates (e.g., *"Never
  send without checking with me first"* -> add to Safety & Confirmation Gates).

## 5. Privacy & Secret Redaction (Hard Rule)

**Never** embed sensitive literals from a recording into any generated
`SKILL.md`, helper script, or example:

- Passwords, passphrases, 2FA/OTP codes
- API keys, OAuth tokens, bearer tokens, private keys
- Session cookies, auth headers, signed URLs with query tokens
- Bank account, credit card, SSN, or government ID numbers
- Private emails, phone numbers, or addresses unless explicitly confirmed as a
  permanent public constant by the user

Replace secrets with:
- Environment variable references (e.g. `${SERVICE_API_KEY}`)
- Runtime user inputs in the `## Inputs` table
- Pre-authenticated browser/app session checks (e.g. *"Verify the user is
  signed in; pause and ask the user to log in if a login screen appears"*)
