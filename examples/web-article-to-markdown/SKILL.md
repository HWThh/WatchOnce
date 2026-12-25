---
name: web-article-to-markdown
description: >-
  Fetches a web article URL, extracts the main body cleanly without navigation
  or ad clutter, and saves it as a formatted Markdown note with YAML metadata
  into a chosen folder. Use this skill when the user wants to archive, clip, or
  save a web article or blog post as a local Markdown file.
---

# Web Article to Markdown

## Overview & Provenance

- **Goal:** Save any web article URL as a clean, metadata-tagged Markdown file inside a target local directory.
- **Compiled by:** WatchOnce from a screen recording (`clip-article-demo.mov`, duration `00:34`) — **example output**.
- **Primary mode:** Fully Automated (Tier 1–2, no Computer Use required)

## Prerequisites

- A web-fetching tool or browser automation capability (for JS-rendered pages).
- Local filesystem write access to `output_dir`.
- Optional: Python 3.9+ for filename slugification and frontmatter formatting.

## Inputs

| Parameter | Type | Required | Default | Description / Example |
| :--- | :--- | :--- | :--- | :--- |
| `article_url` | `url` | Yes | — | Full URL of the article to save (e.g. `https://example.com/post`) |
| `output_dir` | `path` | No | `./notes/articles` | Local folder where the `.md` file will be saved |
| `tags` | `list[string]` | No | `[]` | Optional YAML frontmatter tags (e.g. `["ai", "notes"]`) |

## Execution Strategy

| Step(s) | Tier | Method | Computer Use Needed? |
| :--- | :--- | :--- | :--- |
| Step 1 | Tier 1 (Tier 2 fallback) | HTTP fetch / readability extraction; browser DOM only if JS-gated | No |
| Step 2 | Tier 1 | Local file check + Markdown writer (replaces manual Finder + editor copy/paste) | No |
| Step 3 | Tier 1 | Shell/file verification | No |

*Note:* The original recording used a browser to copy text manually and Finder to
create a file. WatchOnce upgraded those GUI clicks into Tier 1/2 actions.

## Procedure

### Step 1: Fetch & Extract Article Content
- **Source timestamp:** `00:02–00:14`
- **Intent:** Obtain the article title, author (if shown), publish date (if shown), and main readable content without navigation bars, cookie banners, or ads.
- **Tier:** Tier 1 (fallback to Tier 2 browser automation for JS-rendered sites)
- **Action:**
  1. Fetch `article_url` and extract the primary `<article>` / `<main>` content.
  2. Convert headings, lists, links, blockquotes, and code blocks cleanly to GitHub-Flavored Markdown.
- **Verification:** Extracted title is non-empty and body text is meaningful (not a login wall, 404, or cookie page).

### Step 2: Build Filename & Save Markdown File
- **Source timestamp:** `00:15–00:30`
- **Intent:** Store the formatted article in `output_dir` with a clean, portable filename and frontmatter.
- **Tier:** Tier 1
- **Action:**
  1. Ensure `output_dir` exists (`mkdir -p "<output_dir>"`).
  2. Slugify the title to lowercase kebab-case (`YYYY-MM-DD-<title-slug>.md`).
  3. Write YAML frontmatter (`title`, `source`, `clipped_at`, `tags`) followed by a `# <Title>` heading and the cleaned Markdown body.
  4. Never overwrite an existing file silently — append `-2`, `-3`, etc., if a filename collision occurs.
- **Verification:** Target `.md` file exists on disk and is non-empty.

### Step 3: Report Saved Path & Summary
- **Source timestamp:** `00:31–00:34`
- **Intent:** Confirm completion to the user with a clickable file link and quick sanity summary.
- **Tier:** Tier 1
- **Action:** Verify the file starts with valid YAML frontmatter and report the saved path, title, and approximate word count.
- **Verification:** Frontmatter opens and closes with `---` and word count > 0.

## Safety & Confirmation Gates

- This workflow only creates a **new** local `.md` file and does not modify external services or overwrite existing files.
- If the URL appears to contain session tokens or private query parameters, strip them before saving `source` in frontmatter (or ask the user first).

## Error Handling & Fallbacks

- **Paywall / Login required:** Do not bypass authentication. Pause and ask the user whether to open the page in their signed-in browser session or paste the article text.
- **Empty body after HTTP fetch (SPA / JS-heavy site):** Retry once with Tier 2 browser automation and read the rendered article DOM.
- **Cookie banner or popup:** Ignore during content extraction; do not include banner text in the saved Markdown.
