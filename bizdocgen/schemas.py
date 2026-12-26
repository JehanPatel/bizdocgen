"""Pydantic schemas for bizdocgen's structured extraction and executive synthesis."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class BusinessRule(BaseModel):
    """A single operational or policy rule expressed in plain business language."""

    rule_id: str = Field(
        ...,
        description="Short identifier such as BR-001, BR-002.",
    )
    name: str = Field(
        ...,
        description="Concise business name for the rule (no code identifiers).",
    )
    condition: str = Field(
        ...,
        description="Plain-English trigger condition explaining when the rule applies.",
    )
    action_taken: str = Field(
        ...,
        description="What the business process does when the rule applies.",
    )
    exception_handling: str = Field(
        ...,
        description="What happens when the rule is violated or cannot be evaluated.",
    )
    source_module: str = Field(
        ...,
        description="Relative path to the source Python file (used only for traceability/appendix).",
    )


class ModuleBusinessLogic(BaseModel):
    """Extracted business-level summary for a single Python module."""

    module_path: str = Field(
        ...,
        description="Relative path of the module inside the project root.",
    )
    plain_summary: str = Field(
        ...,
        description="Clear, jargon-free summary of what this component accomplishes for the business.",
    )
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key operational responsibilities performed by this component.",
    )
    business_rules: list[BusinessRule] = Field(
        default_factory=list,
        description="Business rules, validations, or thresholds enforced here.",
    )
    inputs: list[str] = Field(
        default_factory=list,
        description="Business inputs accepted (files, records, requests, settings).",
    )
    outputs: list[str] = Field(
        default_factory=list,
        description="Business outputs produced (approved records, reports, alerts).",
    )
    failure_behavior: str = Field(
        default="Stops processing and reports the issue to the responsible team.",
        description="Plain-English description of what happens if this step fails.",
    )
    constants_explained: list[str] = Field(
        default_factory=list,
        description="Key thresholds, limits, time windows, or reference values translated into business terms.",
    )


class ProcessStep(BaseModel):
    """A single end-to-end operational step in the final business document."""

    step_number: int = Field(..., ge=1, description="Sequential step number starting at 1.")
    title: str = Field(..., description="Short, action-oriented step title.")
    description: str = Field(
        ...,
        description="Plain-English narrative of what happens in this step.",
    )
    decision_points: list[str] = Field(
        default_factory=list,
        description="Business decisions, checks, or branching outcomes during this step.",
    )
    systems_touched: list[str] = Field(
        default_factory=list,
        description="Human-readable names of systems, teams, files, or channels involved.",
    )


class SystemIO(BaseModel):
    """An external system, file, report, or communication channel touching the workflow."""

    name: str = Field(..., description="Plain business name of the system, file, or channel.")
    direction: Literal["Input", "Output", "Both"] = Field(
        ...,
        description="Whether information flows into the process, out of it, or both.",
    )
    format_or_channel: str = Field(
        ...,
        description="Business-friendly format or delivery channel (e.g., Spreadsheet, Email Alert, Shared Folder).",
    )
    purpose: str = Field(
        ...,
        description="Why the process interacts with this source or destination.",
    )


class GlossaryItem(BaseModel):
    """A business term and its plain-English definition."""

    term: str = Field(..., description="Business term or acronym used in the document.")
    definition: str = Field(..., description="Short, jargon-free definition.")


class BusinessDocument(BaseModel):
    """The single canonical business document produced by executive synthesis."""

    document_title: str = Field(
        ...,
        description="Clear, executive-ready document title.",
    )
    executive_overview: str = Field(
        ...,
        description="High-level summary written for non-technical managers.",
    )
    business_objective: str = Field(
        ...,
        description="Why this workflow exists and the business outcome it protects or delivers.",
    )
    mermaid_flowchart: str = Field(
        ...,
        description="Valid Mermaid 'flowchart TD' diagram using plain business labels (no code names).",
    )
    process_steps: list[ProcessStep] = Field(
        default_factory=list,
        description="Ordered end-to-end operational walkthrough.",
    )
    business_rules: list[BusinessRule] = Field(
        default_factory=list,
        description="Consolidated master list of business rules.",
    )
    systems_and_data: list[SystemIO] = Field(
        default_factory=list,
        description="Matrix of all inputs, outputs, and external channels.",
    )
    exception_and_escalation_guide: str = Field(
        ...,
        description="Clear guidance on how exceptions, rejections, and failures are handled and escalated.",
    )
    assumptions_and_limits: list[str] = Field(
        default_factory=list,
        description="Key operational assumptions, boundaries, or known limitations.",
    )
    glossary: list[GlossaryItem] = Field(
        default_factory=list,
        description="Plain-English glossary of business terms.",
    )
