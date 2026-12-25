# WatchOnce

**[English](#english) · [中文](#中文)**

> **Do it once manually. Let your Agent run it reliably forever — automating any task you have done.**
> **你只需要手动做这一次，以后都归 Agent —— 自动化任何你做过的任务。**

WatchOnce (`watch-once`) is a portable, cross-agent **Skill** that compiles a screen recording (`.mov`, `.mp4`, `.mkv`, `.webm`, with optional voice narration) into a reusable, automated Agent Skill (`SKILL.md` + optional helper scripts).

---

<a id="english"></a>
## English

### Why WatchOnce?

Writing rigorous SOPs or automation scripts by hand is tedious. Recording your screen takes zero learning curve and captures implicit details people forget to write down. WatchOnce acts as a **workflow compiler**:

```mermaid
flowchart LR
    A["Screen Recording<br/>(.mov/.mp4 + optional audio)"] --> B["1–2. Extract Keyframes & Audio<br/>scripts/extract_frames.py"]
    B --> C["3. Distill Intent & Upgrade Tier<br/>Noise Filter · Redact · 4-Tier Ladder"]
    C --> D["4. Human-in-the-Loop Review<br/>Steps · Variables · Safety Gates"]
    D --> E["5. Mint Target SKILL.md<br/>+ Optional Scripts & Dry-Run"]
```

- **UI-aware keyframe extraction (zero `pip` dependencies):** Uses only Python 3 stdlib + `ffmpeg` / `ffprobe`. Dual-signal change detection (global MAD + `8×6` tile max diff + settling debounce) catches both full-page switches and tiny dropdown/input changes, produces a `contact_sheet.jpg` overview, records normalized `change_bbox` regions, and extracts compact `narration.mp3` audio.
- **No Computer Use required:** Watching a recording only requires vision (multimodal image reading). During compilation, WatchOnce **upgrades GUI clicks into the most reliable execution tier** supported by your Agent — preferring CLI, scripts, APIs, MCP, and semantic browser automation over fragile pixel clicking.
- **Graceful `HUMAN CHECKPOINT` fallback:** If a workflow hits a closed desktop app with no API/CLI and your Agent lacks Computer Use, WatchOnce inserts a clean manual pause-and-resume checkpoint instead of failing.
- **Human-in-the-loop safety:** Always pauses before writing the target skill so you can edit steps, restore filtered noise, confirm variables, and approve safety gates for irreversible actions (send, delete, publish, pay). Secrets and PII are never copied into generated skills.

### Prerequisites

- **Python 3.9+** (standard library only — **no `pip install` needed**)
- **`ffmpeg`** (includes `ffprobe`):
  ```bash
  # macOS
  brew install ffmpeg

  # Ubuntu / Debian
  sudo apt update && sudo apt install -y ffmpeg

  # Windows
  winget install Gyan.FFmpeg
  ```
- *Optional:* `whisper` CLI if you want offline text transcripts (`--transcribe`) alongside `narration.mp3`.

### Installation (Flat Skill Package)

This repository **itself** is the self-contained skill folder (`SKILL.md` sits directly at the repo root). Clone or copy it directly inside your Agent's `skills/` directory — **no nested unpacking required**:

| Agent | Global Install (all projects, recommended) | Project-level Install |
| :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/skills/watch-once` | `<project>/.agents/skills/watch-once` |
| **Claude Code** | `~/.claude/skills/watch-once` | `<project>/.claude/skills/watch-once` |
| **Cursor** | `~/.cursor/skills/watch-once` | `<project>/.cursor/skills/watch-once` |

```bash
# Example: Global install for Antigravity
git clone <this-repo-url> ~/.gemini/config/skills/watch-once

# Example: Global install for Claude Code
git clone <this-repo-url> ~/.claude/skills/watch-once

# Example: Global install for Cursor
git clone <this-repo-url> ~/.cursor/skills/watch-once
```

After installing, restart or open a new chat session so your Agent discovers `watch-once`.

### How to Use

Point your Agent at any screen recording and ask naturally, or invoke `watch-once` explicitly:

```text
Use watch-once to turn /path/to/demo.mov into a reusable skill.
```

WatchOnce will:
1. Extract settled keyframes, a contact sheet, and narration audio into a temporary folder.
2. Analyze the timeline, filter noise, redact secrets, and propose upgraded execution tiers.
3. Show you a structured **HITL review checklist** (steps, variables, safety gates, destination path).
4. Generate `<dest>/<new-skill-name>/SKILL.md` (and optional helper scripts) once you approve.
5. Offer to clean up temporary screenshots and run a safe dry-run verification.

### Recording Tips

- Keep recordings short and focused (**15–90 seconds** for one cohesive task).
- **Turn on your microphone** if convenient and briefly narrate rules or variables (e.g., *"I pick last month's file here"* or *"always skip this popup"*).
- Pause briefly (~0.5s) after key state changes so settled frames are crisp.
- Avoid typing real passwords or API keys while recording — or let WatchOnce redact them during review.

### Repository Layout

```text
WatchOnce/
├── SKILL.md                                  # Core 5-stage skill instructions
├── README.md                                 # Bilingual documentation (EN / 中文)
├── .gitignore
├── scripts/
│   └── extract_frames.py                     # Zero-pip-dep UI keyframe + audio extractor
├── references/
│   ├── analysis_rubric.md                    # Noise filtering, narration alignment & redaction
│   └── execution_tiers.md                    # 4-tier ladder & HUMAN CHECKPOINT pattern
├── templates/
│   └── skill_template.md                     # Standard output template for compiled skills
├── examples/
│   └── web-article-to-markdown/SKILL.md      # Example compiled skill output
└── tests/
    └── test_extract_frames.py                # Automated tests using synthetic ffmpeg videos
```

### Privacy & Security

- Frame and audio extraction runs **100% locally**.
- Raw recordings and temporary screenshots are git-ignored (`.gitignore` excludes `.watch-once-tmp/`, `*.mov`, `*.mp4`, `*.mp3`, etc.).
- At the end of compilation, WatchOnce prompts you to delete the temporary screenshot directory.

### Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

<a id="中文"></a>
## 中文

### 为什么做 WatchOnce？

大多数人很清楚自己怎么点鼠标、怎么在几个软件间完成任务，却很难手写出严谨的 SOP 或自动化脚本。录屏是零学习成本的“编程”，而且自带文字很难描述全的隐性上下文。WatchOnce 就是一个 **「录屏 → 可复用 Skill」的编译器**：

```mermaid
flowchart LR
    A["录屏输入<br/>(.mov/.mp4 + 可选旁白)"] --> B["1–2. 智能抽帧与音轨提取<br/>scripts/extract_frames.py"]
    B --> C["3. 意图蒸馏与执行层升级<br/>降噪 · 脱敏 · 4级执行阶梯"]
    C --> D["4. 人机确认 (HITL)<br/>核对步骤 · 变量 · 安全闸门"]
    D --> E["5. 生成目标 SKILL.md<br/>+ 可选脚本与 Dry-Run 验证"]
```

- **专为桌面 UI 优化的抽帧引擎（零 `pip` 依赖）：** 仅依赖 Python 3 标准库 + 系统 `ffmpeg` / `ffprobe`。采用「全局像素差 + `8×6` 局部网格最大差 + 稳态防抖」双信号检测，既能抓切窗口/跳转，也能抓住只占画面 1–3% 的下拉菜单或输入框变化；同步输出 `contact_sheet.jpg` 总览图、归一化变化区域 `change_bbox` 以及轻量单声道 `narration.mp3`。
- **不强制要求 Computer Use：** 看录屏只需要多模态看图能力；执行阶段则会按当前 Agent 能力进行 **「执行层升级」**——能用 CLI、脚本、API、MCP 或浏览器 DOM 语义自动化解决的，绝不去死记像素坐标点鼠标。
- **`HUMAN CHECKPOINT` 优雅降级：** 若某一步必须操作没有 API/CLI 的封闭桌面软件，而当前 Agent 不支持 Computer Use，WatchOnce 会自动插入清晰的半自动人工断点（暂停等你点一下后继续），而不会让整个自动化失效。
- **人机确认与隐私红线：** 落盘前必须先展示步骤清单、已过滤噪音、参数化变量、以及高危操作（发邮件、删除、发布、支付）确认闸门，经你同意后才生成；绝不会把密码、Token、Cookie 等敏感信息写进生成的 Skill。

### 环境依赖

- **Python 3.9+**（纯标准库，**无需任何 `pip install`**）
- **`ffmpeg`**（自带 `ffprobe`）：
  ```bash
  # macOS
  brew install ffmpeg

  # Ubuntu / Debian
  sudo apt update && sudo apt install -y ffmpeg

  # Windows
  winget install Gyan.FFmpeg
  ```
- *可选：* 如需离线将旁白转成文字（`--transcribe`），可另装 `whisper` CLI。

### 安装方式（整个仓库就是 Skill 文件夹）

本仓库**第一层直接就是完整的 Skill 包**（`SKILL.md` 直接位于仓库根目录），直接克隆或复制到 Agent 的 `skills/` 目录下即可使用，**不需要拆嵌套文件夹**：

| Agent | 全局目录（所有项目通用，推荐） | 项目级目录（仅当前项目） |
| :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/skills/watch-once` | `<项目>/.agents/skills/watch-once` |
| **Claude Code** | `~/.claude/skills/watch-once` | `<项目>/.claude/skills/watch-once` |
| **Cursor** | `~/.cursor/skills/watch-once` | `<项目>/.cursor/skills/watch-once` |

```bash
# Antigravity 全局安装
git clone <你的仓库地址> ~/.gemini/config/skills/watch-once

# Claude Code 全局安装
git clone <你的仓库地址> ~/.claude/skills/watch-once

# Cursor 全局安装
git clone <你的仓库地址> ~/.cursor/skills/watch-once
```

放好后，重启或新开一次对话即可被 Agent 自动识别。

### 使用方法

直接把录屏文件路径发给 Agent：

```text
用 watch-once 帮我把 /path/to/demo.mov 转成一个可以重复使用的 skill。
```

WatchOnce 会按 5 个阶段运行：
1. 自动提取稳态关键帧、缩略总览图和旁白音轨到临时目录。
2. 分析操作时间线、过滤无效噪音、脱敏敏感信息，并规划更稳定的执行层方案。
3. 展示 **HITL 审查清单**（步骤、过滤的噪音、变量表、安全闸门、保存位置）等待你确认。
4. 你确认后生成 `<目标目录>/<新技能名>/SKILL.md`（及必要的辅助脚本）。
5. 提示清理临时截帧目录，并提供一次安全的 Dry-Run 试运行验证。

### 录屏小技巧

- 单次录屏尽量聚焦一个小任务，控制在 **15–90 秒** 效果最佳。
- 方便的话**打开麦克风顺口说一句**规则和变量（例如“这里每次选上个月的文件”、“看到这个弹窗直接跳过”），能大幅提升意图理解准确度。
- 关键切换后稍停顿 ~0.5 秒，截到的稳态画面更清晰。
- 录屏时尽量避免输入真实密码或 API Key（即便不小心录到，WatchOnce 也会在蒸馏阶段强制脱敏）。

### 目录结构

```text
WatchOnce/
├── SKILL.md                                  # 核心 5 阶段指令（英文）
├── README.md                                 # 中英双语说明文档
├── .gitignore
├── scripts/
│   └── extract_frames.py                     # 零 pip 依赖的 UI 关键帧与音轨提取脚本
├── references/
│   ├── analysis_rubric.md                    # 读图顺序、降噪、旁白对齐与隐私脱敏细则
│   └── execution_tiers.md                    # 4 级执行层升级策略与人工断点规范
├── templates/
│   └── skill_template.md                     # 生成目标 SKILL.md 的标准模板
├── examples/
│   └── web-article-to-markdown/SKILL.md      # 生成成品示例
└── tests/
    └── test_extract_frames.py                # 基于 ffmpeg 合成视频的自动化测试
```

### 隐私与安全

- 抽帧与音轨提取 **100% 在本地执行**。
- `.gitignore` 已默认忽略临时抽帧目录（`.watch-once-tmp/`）及常见音视频文件（`*.mov`、`*.mp4`、`*.mp3` 等），防止误提交个人录屏。
- 每次编译完成后会提示删除包含屏幕截图的临时目录。

### 运行测试

```bash
python3 -m unittest discover -s tests -v
```
