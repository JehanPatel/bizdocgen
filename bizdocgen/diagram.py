"""Mermaid flowchart PNG renderer using Playwright with graceful fallback."""

from __future__ import annotations

import html
import tempfile
from pathlib import Path


MERMAID_RENDER_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <style>
    body {{
      margin: 0;
      padding: 24px;
      background: #ffffff;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }}
    #diagram-container {{
      display: inline-block;
      padding: 16px;
      background: #ffffff;
    }}
  </style>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
</head>
<body>
  <div id="diagram-container">
    <pre class="mermaid">{mermaid_code}</pre>
  </div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      theme: "base",
      themeVariables: {{
        fontFamily: "Segoe UI, Roboto, Arial, sans-serif",
        primaryColor: "#EEF2F6",
        primaryBorderColor: "#334155",
        primaryTextColor: "#0F172A",
        lineColor: "#475569",
        secondaryColor: "#F8FAFC",
        tertiaryColor: "#FFFFFF"
      }}
    }});
  </script>
</body>
</html>
"""


def render_mermaid_to_png(
    mermaid_code: str,
    output_path: str | Path,
    timeout_ms: int = 12000,
) -> Path | None:
    """Render a Mermaid diagram string to a PNG image via Playwright.

    Returns the output Path on success, or None if Playwright/browser rendering
    is unavailable or fails so callers can gracefully fall back.
    """
    if not mermaid_code or not mermaid_code.strip():
        return None

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None

    dest = Path(output_path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)

    html_content = MERMAID_RENDER_TEMPLATE.format(
        mermaid_code=html.escape(mermaid_code.strip())
    )

    tmp_html_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".html",
            encoding="utf-8",
            delete=False,
        ) as tmp:
            tmp.write(html_content)
            tmp_html_path = Path(tmp.name)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
                page.goto(tmp_html_path.as_uri(), wait_until="networkidle", timeout=timeout_ms)
                page.wait_for_selector("#diagram-container svg", timeout=timeout_ms)
                container = page.locator("#diagram-container")
                container.screenshot(path=str(dest))
            finally:
                browser.close()

        return dest if dest.is_file() and dest.stat().st_size > 0 else None
    except Exception:
        return None
    finally:
        if tmp_html_path and tmp_html_path.exists():
            try:
                tmp_html_path.unlink()
            except OSError:
                pass
