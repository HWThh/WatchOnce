---
name: {{skill_name}}
description: >-
  {{one_sentence_trigger_description_in_third_person}}
---

# {{Skill Title}}

## Overview & Provenance

- **Goal:** {{concise_goal_statement}}
- **Compiled by:** WatchOnce from a screen recording (`{{source_recording_filename}}`, duration `{{duration}}`) on `{{date}}`.
- **Primary mode:** {{e.g. Fully Automated (Tier 1–2) | Hybrid with Human Checkpoint}}

## Prerequisites

- {{Required CLI tools, runtimes, or MCP servers — e.g. Python 3.9+, browser tool, gh CLI}}
- {{Authentication / environment variables — e.g. SERVICE_API_KEY, logged-in browser session}}
- {{No hardcoded secrets — list variable names only}}

## Inputs

| Parameter | Type | Required | Default | Description / Example |
| :--- | :--- | :--- | :--- | :--- |
| `{{param_name}}` | `string` | Yes | — | {{What this parameter controls and example format}} |
| `{{optional_param}}` | `path` | No | `{{default}}` | {{Optional override description}} |

## Execution Strategy

| Step(s) | Tier | Method | Computer Use Needed? |
| :--- | :--- | :--- | :--- |
| Steps 1–2 | Tier 1 | {{CLI / Script / API / MCP}} | No |
| Step 3 | Tier 2 | {{Browser DOM automation}} | No |

## Procedure

### Step 1: {{Action Title}}
- **Source timestamp:** `{{MM:SS–MM:SS}}`
- **Intent:** {{Business outcome of this step}}
- **Tier:** {{Tier 1 / 2 / 3 / 4 / HUMAN CHECKPOINT}}
- **Action:**
  {{Exact command, script invocation, API/MCP call, semantic browser action, or landmark instruction}}
- **Verification:** {{Concrete condition proving this step succeeded before continuing}}

### Step 2: {{Action Title}}
- **Source timestamp:** `{{MM:SS–MM:SS}}`
- **Intent:** {{Business outcome}}
- **Tier:** {{Tier}}
- **Action:**
  {{Action details}}
- **Verification:** {{Post-condition check}}

## Safety & Confirmation Gates

> **Stop and ask the user for explicit confirmation before:**
> - {{Any irreversible, destructive, financial, or external-facing action (send, delete, publish, overwrite)}}
> - If there are no high-risk side effects, state explicitly that this workflow is read-only or writes only to a new file.

## Error Handling & Fallbacks

- **Missing prerequisite / tool:** {{How to report and recover}}
- **Authentication expired / login screen:** Pause and ask the user to sign in manually; resume after confirmation.
- **Unexpected modal / popup:** {{Safe dismissal rule or escalation}}
- **Verification failed:** Retry once if safe and idempotent; otherwise stop and report the observed state vs. expected state.
