"""Stage 2: Bottom-up Antigravity module business logic extractor with SHA-256 cache."""

from __future__ import annotations

import asyncio
import json
import re
import tempfile
import time
from pathlib import Path
from typing import Callable

from google.antigravity import Agent, LocalAgentConfig
from google.antigravity.hooks.policy import allow, deny
from pydantic import ValidationError

from .analyzer import ModuleMetadata, ProjectAnalysis
from .config import AppConfig, apply_api_key_for_sdk
from .schemas import ModuleBusinessLogic

CACHE_FILENAME = ".bizdocgen_cache.json"

BANNED_JARGON_INSTRUCTION = (
    "STRICT JARGON RULE: Write strictly as a Business Analyst preparing an "
    "Operational SOP for non-technical managers. NEVER use coding jargon in "
    "plain_summary, responsibilities, rule names/conditions/actions/exceptions, "
    "inputs, outputs, failure_behavior, or constants_explained. Specifically ban "
    "terms such as: dict, DataFrame, async, try/except, regex, JSON, loop, class, "
    "tuple, list comprehension, exception handler, stdout, stderr, subprocess, "
    "argparse, useState, useEffect, JSX, TSX, TypeScript, JavaScript, Promise, "
    "callback, or variable names. Translate everything into plain business language "
    "(e.g., 'structured record', 'data table', 'validation check', 'automated alert', "
    "'user screen', 'form submission', 'status dashboard'). "
    "Only keep the exact relative filename in module_path and source_module for traceability."
)

EXTRACTOR_SYSTEM_PROMPT = f"""You are a Senior Business Analyst translating individual software modules (backend Python or frontend web screens/utilities) into plain-English business logic.

You are strictly read-only. You MUST NOT execute commands or modify files. Analyze only the source code and context provided in the prompt.

{BANNED_JARGON_INSTRUCTION}

Return ONLY a single valid JSON object matching the exact schema requested—no markdown prose before or after."""


def _extract_json_object(raw_text: str) -> dict:
    """Robustly extract and parse a JSON object from an LLM response."""
    text = raw_text.strip()
    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def load_cache(cache_path: Path) -> dict[str, dict]:
    """Load the SHA-256 keyed extraction cache from disk."""
    if not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_cache(cache_path: Path, cache: dict[str, dict]) -> None:
    """Atomically persist the SHA-256 keyed extraction cache to disk."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(cache, indent=2, ensure_ascii=False)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=cache_path.parent,
            prefix=".bizdocgen_cache_",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp.write(serialized)
            tmp_path = Path(tmp.name)
        tmp_path.replace(cache_path)
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _build_extraction_prompt(
    meta: ModuleMetadata,
    source_code: str,
    child_summaries: dict[str, str],
) -> str:
    schema_json = json.dumps(ModuleBusinessLogic.model_json_schema(), indent=2)

    child_block = "None (this is a leaf component with no local dependencies)."
    if child_summaries:
        lines = [
            f"- {dep}: {summary}" for dep, summary in child_summaries.items()
        ]
        child_block = "\n".join(lines)

    constants_block = (
        "\n".join(f"- {k} = {v}" for k, v in meta.constants.items())
        if meta.constants
        else "None detected."
    )
    urls_block = (
        "\n".join(f"- {u}" for u in meta.urls) if meta.urls else "None detected."
    )
    endpoints_block = (
        "\n".join(f"- {e}" for e in meta.api_endpoints)
        if meta.api_endpoints
        else "None detected."
    )
    files_block = (
        "\n".join(f"- {p}" for p in meta.file_paths)
        if meta.file_paths
        else "None detected."
    )
    lang_label = meta.language.capitalize()
    focus_note = (
        "For user-facing frontend screens/controls, describe what users see, enter, filter, or trigger and how results/errors are presented."
        if meta.language in ("javascript", "typescript")
        else "For backend workflows/services, describe the business checks, processing steps, routing rules, and data updates."
    )

    return f"""Analyze the following {lang_label} module and extract its business logic.
{focus_note}

Module path: {meta.rel_path}

Already-analyzed helper components called by this module:
{child_block}

Deterministic facts detected via static analysis:
Top-level constants/thresholds:
{constants_block}

API routes/endpoints detected:
{endpoints_block}

External URLs/endpoints:
{urls_block}

File paths referenced:
{files_block}

Source code of {meta.rel_path}:
```{meta.language}
{source_code}
```

Respond with ONLY a valid JSON object conforming to this Pydantic JSON Schema:
{schema_json}

Ensure:
- `module_path` is "{meta.rel_path}".
- Every item in `business_rules` sets `source_module` to "{meta.rel_path}" and uses sequential IDs like "BR-01", "BR-02" scoped clearly.
- Translate every important constant/threshold into plain business language in `constants_explained`.
- Follow the STRICT JARGON RULE with zero coding jargon in business-facing text."""


async def _run_extractor_agent(prompt: str) -> str:
    config = LocalAgentConfig(
        system_instructions=EXTRACTOR_SYSTEM_PROMPT,
        policies=[deny("*"), allow("finish")],
    )
    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        return await response.text()


def _extract_module_via_ai(
    meta: ModuleMetadata,
    child_summaries: dict[str, str],
    config: AppConfig,
) -> ModuleBusinessLogic:
    apply_api_key_for_sdk(config)
    source_code = meta.abs_path.read_text(encoding="utf-8", errors="replace")
    prompt = _build_extraction_prompt(meta, source_code, child_summaries)

    last_error: Exception | None = None
    for attempt in range(config.max_retries):
        try:
            raw = asyncio.run(
                asyncio.wait_for(
                    _run_extractor_agent(prompt),
                    timeout=config.request_timeout_seconds,
                )
            )
            payload = _extract_json_object(raw)
            payload.setdefault("module_path", meta.rel_path)
            for rule in payload.get("business_rules", []):
                if isinstance(rule, dict):
                    rule.setdefault("source_module", meta.rel_path)
            return ModuleBusinessLogic.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = exc
            prompt = (
                f"Your previous output could not be parsed as valid JSON matching the schema.\n"
                f"Error: {exc}\n\n"
                f"Return ONLY the corrected raw JSON object.\n\n"
                f"Original task:\n{_build_extraction_prompt(meta, source_code, child_summaries)}"
            )
        except Exception as exc:
            last_error = exc
            if attempt < config.max_retries - 1:
                time.sleep(2 ** attempt)

    raise RuntimeError(
        f"Failed to extract valid ModuleBusinessLogic for {meta.rel_path} "
        f"after {config.max_retries} attempt(s): {last_error}"
    )


def extract_all_modules(
    analysis: ProjectAnalysis,
    *,
    config: AppConfig,
    use_cache: bool = True,
    cache_path: Path | None = None,
    on_progress: Callable[[str, str, int, int], None] | None = None,
) -> tuple[list[ModuleBusinessLogic], int, int]:
    """Extract business logic for every module in bottom-up order.

    Returns (list_of_module_logic, cached_count, analyzed_count).
    """
    resolved_cache_path = cache_path or (analysis.project_root / CACHE_FILENAME)
    cache = load_cache(resolved_cache_path) if use_cache else {}

    extracted_by_path: dict[str, ModuleBusinessLogic] = {}
    ordered_results: list[ModuleBusinessLogic] = []
    cached_count = 0
    analyzed_count = 0
    total = len(analysis.bottom_up_order)

    for idx, rel_path in enumerate(analysis.bottom_up_order, start=1):
        meta = analysis.modules[rel_path]

        if use_cache and meta.sha256 in cache:
            try:
                logic = ModuleBusinessLogic.model_validate(cache[meta.sha256])
                # Ensure module_path matches current location even if moved
                if logic.module_path != rel_path:
                    logic = logic.model_copy(update={"module_path": rel_path})
                extracted_by_path[rel_path] = logic
                ordered_results.append(logic)
                cached_count += 1
                if on_progress:
                    on_progress(rel_path, "cached", idx, total)
                continue
            except ValidationError:
                pass

        # Inject already-extracted plain_summary of child modules
        child_summaries = {
            dep: extracted_by_path[dep].plain_summary
            for dep in meta.dependencies
            if dep in extracted_by_path
        }

        if on_progress:
            on_progress(rel_path, "analyzing", idx, total)

        logic = _extract_module_via_ai(meta, child_summaries, config=config)
        extracted_by_path[rel_path] = logic
        ordered_results.append(logic)
        analyzed_count += 1

        if use_cache:
            cache[meta.sha256] = logic.model_dump()
            save_cache(resolved_cache_path, cache)

    return ordered_results, cached_count, analyzed_count
