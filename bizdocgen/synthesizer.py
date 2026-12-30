"""Stage 3: Executive synthesis into a single BusinessDocument via Antigravity."""

from __future__ import annotations

import asyncio
import json
import re
import time

from google.antigravity import Agent, LocalAgentConfig
from google.antigravity.hooks.policy import allow, deny
from pydantic import ValidationError

from .analyzer import ProjectAnalysis
from .config import AppConfig, apply_api_key_for_sdk
from .extractor import BANNED_JARGON_INSTRUCTION, _extract_json_object
from .schemas import BusinessDocument, ModuleBusinessLogic

SYNTHESIZER_SYSTEM_PROMPT = f"""You are a Principal Business Analyst and Operational Excellence Lead.
Your job is to synthesize structured component summaries into ONE cohesive, executive-ready Business Working Document / Standard Operating Procedure (SOP).

You are strictly read-only. You MUST NOT execute commands or modify files.

{BANNED_JARGON_INSTRUCTION}

Additional rules for the executive document:
- Re-number consolidated `business_rules` cleanly as `BR-001`, `BR-002`, `BR-003`, ...
- Preserve `source_module` on every rule so an optional technical appendix can trace it back to the source file.
- Produce a valid Mermaid `flowchart TD` diagram in `mermaid_flowchart` using short, plain business node labels (no parentheses/brackets inside unquoted labels, no code filenames, no function names).
- Keep the tone calm, authoritative, clear, and concise for busy directors and operations managers.
- Return ONLY a single valid JSON object matching the exact schema requested."""


def _normalize_mermaid(raw: str) -> str:
    """Clean accidental markdown fences from the Mermaid flowchart string."""
    cleaned = raw.strip()
    fence = re.search(r"```(?:mermaid)?\s*(.*?)\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    if not cleaned.startswith(("flowchart", "graph")):
        cleaned = "flowchart TD\n" + cleaned
    return cleaned


def _build_synthesis_prompt(
    analysis: ProjectAnalysis,
    module_summaries: list[ModuleBusinessLogic],
) -> str:
    schema_json = json.dumps(BusinessDocument.model_json_schema(), indent=2)
    hierarchy = analysis.format_hierarchy()
    summaries_json = json.dumps(
        [m.model_dump() for m in module_summaries],
        indent=2,
        ensure_ascii=False,
    )

    return f"""Synthesize the following structured component summaries and call hierarchy into ONE complete BusinessDocument JSON object.

Project name: {analysis.project_root.name}

High-level component hierarchy:
{hierarchy}

Structured component business logic (ordered bottom-up, leaf components first):
{summaries_json}

Respond with ONLY a valid JSON object conforming to this Pydantic JSON Schema:
{schema_json}

Requirements:
- `mermaid_flowchart` must start with `flowchart TD` and depict the end-to-end business process including key decision diamonds (e.g., valid vs. invalid, alert escalation) using plain business labels in double quotes like `A["Receive Batch"]`.
- `process_steps` must be numbered sequentially starting at 1 and tell a cohesive end-to-end story (not just one step per file). If both frontend screens and backend workflows exist, weave them together into the user-to-system operational journey.
- `business_rules` must consolidate all important rules across all components with sequential IDs `BR-001`, `BR-002`, etc., preserving each rule's `source_module`.
- `systems_and_data` must list all business inputs, outputs, reports, and alert channels.
- `glossary` must define key business terms in plain English.
- Zero coding jargon anywhere in the document."""


async def _run_synthesizer_agent(prompt: str) -> str:
    config = LocalAgentConfig(
        system_instructions=SYNTHESIZER_SYSTEM_PROMPT,
        policies=[deny("*"), allow("finish")],
    )
    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        return await response.text()


def synthesize_business_document(
    analysis: ProjectAnalysis,
    module_summaries: list[ModuleBusinessLogic],
    *,
    config: AppConfig,
) -> BusinessDocument:
    """Synthesize structured ModuleBusinessLogic items into a single BusinessDocument.

    Note: Never passes raw source code to the synthesis agent.
    """
    apply_api_key_for_sdk(config)
    prompt = _build_synthesis_prompt(analysis, module_summaries)

    last_error: Exception | None = None
    for attempt in range(config.max_retries):
        try:
            raw = asyncio.run(
                asyncio.wait_for(
                    _run_synthesizer_agent(prompt),
                    timeout=config.request_timeout_seconds,
                )
            )
            payload = _extract_json_object(raw)
            if "mermaid_flowchart" in payload and isinstance(
                payload["mermaid_flowchart"], str
            ):
                payload["mermaid_flowchart"] = _normalize_mermaid(
                    payload["mermaid_flowchart"]
                )
            return BusinessDocument.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = exc
            prompt = (
                f"Your previous output failed JSON/schema validation.\n"
                f"Error: {exc}\n\n"
                f"Return ONLY the corrected raw JSON object.\n\n"
                f"Original task:\n{_build_synthesis_prompt(analysis, module_summaries)}"
            )
        except Exception as exc:
            last_error = exc
            if attempt < config.max_retries - 1:
                time.sleep(2 ** attempt)

    raise RuntimeError(
        f"Failed to synthesize valid BusinessDocument after "
        f"{config.max_retries} attempt(s): {last_error}"
    )
