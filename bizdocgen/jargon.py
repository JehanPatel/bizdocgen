"""Deterministic jargon audit for generated BusinessDocument content."""

from __future__ import annotations

import re

from .schemas import BusinessDocument

BANNED_TERMS: tuple[str, ...] = (
    "dict",
    "dataframe",
    "async",
    "try/except",
    "regex",
    "json",
    "loop",
    "class",
    "usestate",
    "useeffect",
    "jsx",
    "tsx",
    "typescript",
    "javascript",
    "promise",
)

_PATTERNS = [
    (term, re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE))
    for term in BANNED_TERMS
]


def audit_jargon(doc: BusinessDocument) -> list[str]:
    """Scan main business sections for banned coding jargon.

    Excludes technical traceability fields (`source_module`). Returns a list
    of human-readable warning strings.
    """
    sections: list[tuple[str, str]] = [
        ("document_title", doc.document_title),
        ("executive_overview", doc.executive_overview),
        ("business_objective", doc.business_objective),
        ("exception_and_escalation_guide", doc.exception_and_escalation_guide),
    ]
    for step in doc.process_steps:
        sections.append((f"step {step.step_number} ({step.title})", f"{step.title} {step.description} {' '.join(step.decision_points)}"))
    for rule in doc.business_rules:
        sections.append((f"rule {rule.rule_id}", f"{rule.name} {rule.condition} {rule.action_taken} {rule.exception_handling}"))
    for io_item in doc.systems_and_data:
        sections.append((f"system {io_item.name}", f"{io_item.name} {io_item.format_or_channel} {io_item.purpose}"))
    for assumption in doc.assumptions_and_limits:
        sections.append(("assumptions_and_limits", assumption))
    for g in doc.glossary:
        sections.append((f"glossary ({g.term})", f"{g.term} {g.definition}"))

    hits: list[str] = []
    seen: set[tuple[str, str]] = set()
    for location, text in sections:
        for term, pattern in _PATTERNS:
            if pattern.search(text):
                key = (term, location)
                if key not in seen:
                    seen.add(key)
                    hits.append(f"'{term}' found in {location}")
    return hits
