# bizdocgen

**Deterministic-first, bottom-up business documentation generator for Python projects.**

`bizdocgen` analyzes an entire **Python** and/or **JavaScript / TypeScript / React** project—including nested local modules, frontend screens, API endpoints, and subprocess-invoked `.py` scripts—and produces a clear, jargon-free Business Working Document / Standard Operating Procedure (SOP) in **Word (`.docx`)**, **standalone HTML (`.html`)**, or **both**.

---

## Key Features

- **4-Stage Deterministic-First Pipeline**
  1. **Static Analysis & Dependency Graph (`analyzer.py`)** — 0 AI calls. Parses Python (`.py`) via AST and JS/TS/React (`.ts`, `.tsx`, `.js`, `.jsx`, `.mjs`, `.cjs`, skipping `.d.ts`) to resolve local imports, `@/` aliases, `subprocess` / `os.system` / `runpy` script calls, top-level constants, URLs, API endpoints, and file paths. Breaks circular dependencies deterministically and sorts modules bottom-up.
  2. **Bottom-Up Extraction (`extractor.py`)** — Summarizes leaf modules first and injects child `plain_summary` context into parent modules. Caches results atomically in `.bizdocgen_cache.json` keyed by file SHA-256 hash.
  3. **Executive Synthesis (`synthesizer.py`)** — Feeds only structured `ModuleBusinessLogic` summaries and the call hierarchy (never raw source code) into the AI agent to produce a single `BusinessDocument` schema with a Mermaid `flowchart TD` diagram.
  4. **Deterministic Export (`render_docx.py` / `render_html.py`)** — 0 extra AI calls. Generates styled Word (`.docx`) with embedded Mermaid PNG (via Playwright, with structured step-box fallback) and/or a self-contained HTML file with sticky sidebar TOC, inline Mermaid rendering, and Print / Save-as-PDF support.
- **Strict Config-File API Key Loading** — Reads `gemini_api_key` exclusively from `config.json` (never implicitly from environment variables). `config.json` is listed in `.gitignore`.
- **Read-Only Agent Security Guardrail** — Every Antigravity agent is locked down with `policies=[deny("*"), allow("finish")]` so it cannot execute shell commands or modify files.
- **Jargon Filter & Audit** — Prompts enforce non-technical Business Analyst / SOP language, and a deterministic post-synthesis audit (`jargon.py`) flags any banned terms (`dict`, `DataFrame`, `async`, `try/except`, `regex`, `JSON`, `loop`, `class`) that slip into the main body.

---

## Directory Structure

```text
BizDocGen/
├── config.example.json      # Safe config template (copy to config.json)
├── config.json              # Your local config with gemini_api_key (gitignored)
├── .gitignore
├── pyproject.toml
├── README.md
├── bizdocgen/
│   ├── __init__.py
│   ├── cli.py               # CLI entrypoint
│   ├── config.py            # Config-file-only loader & validator
│   ├── schemas.py           # Pydantic data contracts
│   ├── analyzer.py          # Stage 1: AST & networkx dependency graph
│   ├── extractor.py         # Stage 2: Bottom-up module extraction + SHA-256 cache
│   ├── synthesizer.py       # Stage 3: Executive synthesis + Mermaid flowchart
│   ├── jargon.py            # Deterministic post-synthesis jargon audit
│   ├── diagram.py           # Playwright Mermaid -> PNG renderer (with fallback)
│   ├── render_docx.py       # Stage 4a: Word (.docx) generator
│   └── render_html.py       # Stage 4b: Self-contained HTML generator
└── demo_project/            # Realistic 4-file test workflow
    ├── main.py
    ├── validator.py
    ├── notify_team.py
    └── utils/
        └── transformer.py
```

---

## Prerequisites

- **Python 3.10+**
- A valid **Gemini API key**
- (Optional) Playwright Chromium browser for rendering Mermaid flowcharts as PNG images inside `.docx` outputs

---

## Setup Guide (PowerShell)

Run these commands once from the repository root:

```powershell
# 1. Create and activate the virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install bizdocgen and dependencies
python -m pip install --upgrade pip
pip install -e .

# 3. (Optional) Install Playwright Chromium for flowchart PNG rendering in .docx
#    If skipped, Word documents cleanly fall back to a formatted step-flow box.
playwright install chromium

# 4. Create your local config.json from the template
Copy-Item config.example.json config.json
```

Open `config.json` and replace `YOUR_GEMINI_API_KEY` with your real API key:

```json
{
  "gemini_api_key": "YOUR_ACTUAL_GEMINI_API_KEY",
  "default_format": "both",
  "default_out_dir": "./docs_output",
  "request_timeout_seconds": 120,
  "max_retries": 3,
  "extra_excluded_dirs": []
}
```

> **Security note:** `config.json` is ignored by `.gitignore`. Never commit your real API key to source control.

---

## Configuration Reference (`config.json`)

`bizdocgen` looks for `config.json` in the following order:
1. Path passed via `--config <path>`
2. `./config.json` in the current working directory
3. `<BizDocGen repo root>/config.json` (so running against another repo from anywhere works automatically)

| Key | Type | Default | Description |
| --- | --- | --- | --- |
| `gemini_api_key` | string | *(required)* | Gemini API key used by the Antigravity SDK. |
| `default_format` | string | `"both"` | Default output format: `"docx"`, `"html"`, or `"both"`. |
| `default_out_dir` | string | `"./docs_output"` | Default output directory for generated documents. |
| `request_timeout_seconds` | integer | `120` | Per-call timeout for AI extraction and synthesis requests. |
| `max_retries` | integer | `3` | Retry count (with exponential backoff) for transient failures or invalid JSON. |
| `extra_excluded_dirs` | list[string] | `[]` | Additional folder names to skip during project discovery (beyond `.venv`, `__pycache__`, `tests`, `.git`, etc.). |

---

## Usage Commands (PowerShell)

### 1. Run on the Included Demo Project

```powershell
.\.venv\Scripts\Activate.ps1
bizdocgen .\demo_project --entry main.py --format both --out-dir .\docs_output
```

### 2. Run on Any Other Repository

```powershell
<path-to-bizdocgen>\.venv\Scripts\Activate.ps1

# Scan all Python files in another repo
bizdocgen "<path-to-other-repo>" --format both --out-dir "<path-to-other-repo>\docs_output"
```

### 3. Common Options

```powershell
# Scope to a specific entry script (only reachable imports and subprocess scripts)
bizdocgen "<path-to-other-repo>" --entry "main.py" --format both --out-dir ".\docs_output"

# Include the optional Technical Traceability appendix (maps rules back to .py files)
bizdocgen "<path-to-other-repo>" --entry "main.py" --format both --tech-appendix --out-dir ".\docs_output"

# Use an explicit config file
bizdocgen "<path-to-other-repo>" --config "<path-to-config>\config.json" --format both

# Export only Word or only HTML
bizdocgen "<path-to-other-repo>" --format docx --out-dir ".\docs_output"
bizdocgen "<path-to-other-repo>" --format html --out-dir ".\docs_output"

# Ignore .bizdocgen_cache.json and force fresh extraction
bizdocgen "<path-to-other-repo>" --no-cache --format both --out-dir ".\docs_output"

# Check installed version
bizdocgen --version
```

---

## CLI Options Summary

| Flag | Default | Description |
| --- | --- | --- |
| `project_path` | *(required)* | Target Python project directory. |
| `--config` | Auto-discovered | Explicit path to `config.json`. |
| `--entry` | `None` | Optional entry `.py` script to scope analysis. |
| `--format` | From `config.json` | Output format: `docx`, `html`, or `both`. |
| `--out-dir` | From `config.json` | Directory where generated files are saved. |
| `--tech-appendix` | `False` | Append Technical Traceability mapping rules to `.py` filenames. |
| `--no-cache` | `False` | Bypass `.bizdocgen_cache.json` and re-analyze all modules. |
| `--version` | — | Print `bizdocgen` version and exit. |

---

## Exit Codes

- `0` — Success
- `1` — Runtime error (analysis, extraction, synthesis, or rendering failure)
- `2` — Configuration or input path error (missing/invalid `config.json` or `project_path`)

---

## Troubleshooting

- **`Configuration file not found`** — Copy `config.example.json` to `config.json` in the repository root (or pass `--config <path>`).
- **`must contain a valid non-empty 'gemini_api_key'`** — Replace the placeholder `"YOUR_GEMINI_API_KEY"` in `config.json` with your actual key.
- **No PNG flowchart in `.docx`** — Run `playwright install chromium` inside `.venv`, or rely on the built-in structured step-flow box fallback.
- **Re-running after small code edits** — Unchanged modules are served instantly from `.bizdocgen_cache.json`; use `--no-cache` to force a full refresh.
