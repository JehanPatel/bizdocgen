# Contributing to bizdocgen

Thank you for your interest in contributing to **bizdocgen**!

## Code of Conduct

This project adheres to the [Contributor Covenant Code of Conduct](CODE_OF_CONDUCT.md). By participating, you are expected to uphold this code.

## Getting Started

1. Fork the repository and create a new branch from `main`.
2. Set up a local virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -e .
   ```
3. Copy `config.example.json` to `config.json` and add your local Gemini API key for end-to-end testing.
   - **Never** commit `config.json` or any real API key.

## Development Guidelines

- **Keep agents read-only:** Any new Antigravity agent must enforce `policies=[deny("*"), allow("finish")]`.
- **Preserve the jargon filter:** Main business output sections must remain free of coding jargon (`dict`, `DataFrame`, `async`, `try/except`, `regex`, `JSON`, `loop`, `class`).
- **Keep paths portable:** Do not commit machine-specific file paths in code, docs, or templates.
- **Deterministic first:** Prefer static AST/graph logic in `analyzer.py` over extra AI calls.
- **Verify syntax before pushing:**
  ```powershell
  python -m compileall -q bizdocgen demo_project
  ```

## Submitting a Pull Request

1. Keep PRs focused on a single feature, fix, or documentation update.
2. Describe **what** changed, **why**, and how you tested it (for example, running against `demo_project/`).
3. Ensure `git status` does **not** include `config.json`, `.venv/`, `.bizdocgen_cache.json`, or generated files in `docs_output/`.

## Reporting Bugs & Requesting Features

Use the GitHub Issue templates in `.github/ISSUE_TEMPLATE/` to report bugs or propose improvements.
