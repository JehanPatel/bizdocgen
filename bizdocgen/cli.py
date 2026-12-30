"""CLI entrypoint for bizdocgen."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .analyzer import analyze_project
from .config import load_config
from .extractor import extract_all_modules
from .jargon import audit_jargon
from .render_docx import render_docx
from .render_html import render_html
from .synthesizer import synthesize_business_document


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bizdocgen",
        description=(
            "Analyze a Python project and generate a jargon-free business working "
            "document in Word (.docx), standalone HTML (.html), or both."
        ),
    )
    parser.add_argument(
        "project_path",
        help="Path to the target Python project directory.",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to config.json containing gemini_api_key (defaults to ./config.json or package root config.json).",
    )
    parser.add_argument(
        "--entry",
        default=None,
        help="Optional entry .py script (scopes analysis to reachable modules).",
    )
    parser.add_argument(
        "--format",
        choices=("docx", "html", "both"),
        default=None,
        help="Output document format (overrides default_format in config.json).",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Directory where output documents will be written (overrides default_out_dir in config.json).",
    )
    parser.add_argument(
        "--tech-appendix",
        action="store_true",
        default=False,
        help="Include optional Technical Traceability appendix mapping rules to .py files.",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        default=False,
        help="Ignore .bizdocgen_cache.json and force fresh AI extraction.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Load configuration strictly from config.json
    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    output_format = args.format or config.default_format
    out_dir = Path(args.out_dir or config.default_out_dir).resolve()
    project_root = Path(args.project_path).resolve()

    if not project_root.is_dir():
        print(f"Error: Project directory not found: {project_root}", file=sys.stderr)
        return 2

    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"Using config: {config.source_path}")

    # Stage 1: Deterministic AST & Dependency Graph Analysis
    print(f"[1/4] Analyzing project structure in: {project_root}")
    try:
        analysis = analyze_project(
            project_root,
            entry_file=args.entry,
            extra_excluded_dirs=config.extra_excluded_dirs,
        )
    except Exception as exc:
        print(f"Error during static analysis: {exc}", file=sys.stderr)
        return 1

    lang_summary = ", ".join(
        f"{count} {lang}" for lang, count in analysis.language_counts().items()
    )
    print(f"      Discovered {len(analysis.modules)} module(s) ({lang_summary}).")
    if analysis.broken_cycles:
        print(
            f"      Resolved {len(analysis.broken_cycles)} circular dependency link(s) deterministically."
        )
    print(f"      Bottom-up order: {' -> '.join(analysis.bottom_up_order)}")

    # Stage 2: Bottom-Up Business Logic Extraction
    use_cache = not args.no_cache
    print(
        f"[2/4] Extracting module business logic "
        f"(cache: {'enabled' if use_cache else 'disabled'})..."
    )

    def _report_progress(rel_path: str, status: str, idx: int, total: int) -> None:
        label = "CACHED   " if status == "cached" else "ANALYZING"
        print(f"      ({idx}/{total}) [{label}] {rel_path}")

    try:
        module_summaries, cached_count, analyzed_count = extract_all_modules(
            analysis,
            config=config,
            use_cache=use_cache,
            on_progress=_report_progress,
        )
    except Exception as exc:
        print(f"Error during module extraction: {exc}", file=sys.stderr)
        return 1

    print(
        f"      Extraction complete: {cached_count} cached, {analyzed_count} analyzed."
    )

    # Stage 3: Executive Synthesis
    print("[3/4] Synthesizing executive BusinessDocument...")
    try:
        biz_doc = synthesize_business_document(analysis, module_summaries, config=config)
    except Exception as exc:
        print(f"Error during executive synthesis: {exc}", file=sys.stderr)
        return 1
    print(f"      Synthesized: \"{biz_doc.document_title}\"")

    jargon_warnings = audit_jargon(biz_doc)
    if jargon_warnings:
        print(
            f"      Warning: Jargon audit flagged {len(jargon_warnings)} term(s) "
            f"(review recommended):"
        )
        for warning in jargon_warnings[:10]:
            print(f"        - {warning}")

    # Stage 4: Deterministic Rendering
    print(f"[4/4] Exporting document(s) (format: {output_format})...")
    stem = f"{analysis.project_root.name}_business_sop"
    outputs: list[Path] = []

    try:
        if output_format in ("docx", "both"):
            docx_path = render_docx(
                biz_doc,
                analysis,
                out_dir / f"{stem}.docx",
                module_summaries=module_summaries,
                include_tech_appendix=args.tech_appendix,
            )
            outputs.append(docx_path)

        if output_format in ("html", "both"):
            html_path = render_html(
                biz_doc,
                analysis,
                out_dir / f"{stem}.html",
                module_summaries=module_summaries,
                include_tech_appendix=args.tech_appendix,
            )
            outputs.append(html_path)
    except Exception as exc:
        print(f"Error during document rendering: {exc}", file=sys.stderr)
        return 1

    print("Done! Generated output file(s):")
    for path in outputs:
        print(f"  - {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
