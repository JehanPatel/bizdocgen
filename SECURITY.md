# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `0.1.x` | Yes |

## Security Design

`bizdocgen` is built with conservative defaults:

- **Read-only AI agents:** All Antigravity agents are locked down with `policies=[deny("*"), allow("finish")]` and cannot run shell commands or modify files.
- **Config-file-only credentials:** `gemini_api_key` is loaded exclusively from `config.json` (ignored by `.gitignore`). Never commit `config.json` or paste real keys into issues or pull requests.
- **No raw source code in synthesis:** Stage 3 synthesis receives only structured business summaries and the call hierarchy.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities or leaked credentials.

Instead, report vulnerabilities privately using **GitHub Security Advisories** ("Report a vulnerability" under the repository's **Security** tab).

When reporting, please include:
- A clear description of the issue and potential impact.
- Steps to reproduce or a minimal proof of concept.
- Your `bizdocgen` version (`bizdocgen --version`) and Python version.

We aim to acknowledge reports promptly and provide a fix or mitigation once verified.
