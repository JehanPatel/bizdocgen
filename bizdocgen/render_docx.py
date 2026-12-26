"""Stage 4a: Clean, executive-ready Word (.docx) renderer using python-docx."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

from .analyzer import ProjectAnalysis
from .diagram import render_mermaid_to_png
from .schemas import BusinessDocument, ModuleBusinessLogic

# Neutral executive palette
COLOR_PRIMARY = RGBColor(0x1E, 0x29, 0x3B)     # Slate 800
COLOR_ACCENT = RGBColor(0x25, 0x63, 0xEB)      # Blue 600
COLOR_MUTED = RGBColor(0x64, 0x74, 0x8B)       # Slate 500
COLOR_TEXT = RGBColor(0x0F, 0x17, 0x2A)        # Slate 900

HEX_HEADER_BG = "1E293B"
HEX_ROW_ALT = "F8FAFC"
HEX_BOX_BG = "F1F5F9"
HEX_BORDER = "CBD5E1"


def _set_cell_shading(cell, color_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top=80, bottom=80, left=120, right=120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table, color: str = HEX_BORDER, sz: str = "4") -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="none"/>'
        f'  <w:right w:val="none"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _set_row_cant_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))


def _set_row_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))


def _add_bottom_border_to_paragraph(paragraph, color_hex: str = "2563EB", sz: str = "12") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color_hex}"/>'
        f"</w:pBdr>"
    )
    p_pr.append(p_bdr)


def _add_section_heading(doc: Document, title: str) -> None:
    heading = doc.add_paragraph()
    heading.paragraph_format.space_before = Pt(16)
    heading.paragraph_format.space_after = Pt(6)
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(title)
    run.font.name = "Calibri"
    run.font.size = Pt(14)
    run.font.bold = True
    run.font.color.rgb = COLOR_PRIMARY
    _add_bottom_border_to_paragraph(heading, color_hex=HEX_BORDER, sz="6")


def _add_styled_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float] | None = None,
) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    # Header row
    hdr_row = table.rows[0]
    _set_row_header(hdr_row)
    _set_row_cant_split(hdr_row)
    for idx, text in enumerate(headers):
        cell = hdr_row.cells[idx]
        if col_widths:
            cell.width = Inches(col_widths[idx])
        _set_cell_shading(cell, HEX_HEADER_BG)
        _set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(text)
        r.font.name = "Calibri"
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Data rows
    for row_idx, row_data in enumerate(rows):
        row = table.add_row()
        _set_row_cant_split(row)
        bg = HEX_ROW_ALT if row_idx % 2 == 1 else "FFFFFF"
        for idx, value in enumerate(row_data):
            cell = row.cells[idx]
            if col_widths:
                cell.width = Inches(col_widths[idx])
            _set_cell_shading(cell, bg)
            _set_cell_margins(cell, top=75, bottom=75, left=100, right=100)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(value))
            r.font.name = "Calibri"
            r.font.size = Pt(9.0)
            r.font.color.rgb = COLOR_TEXT
            if idx == 0 and len(str(value)) <= 12:
                r.font.bold = True

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(6)


def _add_fallback_step_flow(doc: Document, biz_doc: BusinessDocument) -> None:
    """Clean structured box fallback when Playwright/Mermaid PNG rendering is unavailable."""
    note = doc.add_paragraph()
    note.paragraph_format.space_after = Pt(6)
    nr = note.add_run("Process Flow Summary (visual diagram rendered as structured steps)")
    nr.font.size = Pt(9)
    nr.font.italic = True
    nr.font.color.rgb = COLOR_MUTED

    for idx, step in enumerate(biz_doc.process_steps):
        box = doc.add_table(rows=1, cols=1)
        box.alignment = WD_TABLE_ALIGNMENT.CENTER
        box.autofit = False
        cell = box.rows[0].cells[0]
        cell.width = Inches(6.5)
        _set_cell_shading(cell, HEX_BOX_BG)
        _set_cell_margins(cell, top=90, bottom=90, left=140, right=140)
        _set_table_borders(box, color="94A3B8", sz="6")
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(2)
        title_run = p.add_run(f"Step {step.step_number}: {step.title}")
        title_run.font.name = "Calibri"
        title_run.font.size = Pt(10)
        title_run.font.bold = True
        title_run.font.color.rgb = COLOR_PRIMARY
        if step.decision_points:
            dp = cell.add_paragraph()
            dp.paragraph_format.space_after = Pt(0)
            dpr = dp.add_run("Decision: " + " | ".join(step.decision_points))
            dpr.font.name = "Calibri"
            dpr.font.size = Pt(8.5)
            dpr.font.color.rgb = COLOR_MUTED

        if idx < len(biz_doc.process_steps) - 1:
            arrow = doc.add_paragraph()
            arrow.alignment = WD_ALIGN_PARAGRAPH.CENTER
            arrow.paragraph_format.space_before = Pt(2)
            arrow.paragraph_format.space_after = Pt(2)
            ar = arrow.add_run("▼")
            ar.font.size = Pt(10)
            ar.font.color.rgb = COLOR_ACCENT


def render_docx(
    biz_doc: BusinessDocument,
    analysis: ProjectAnalysis,
    output_path: str | Path,
    *,
    module_summaries: list[ModuleBusinessLogic] | None = None,
    include_tech_appendix: bool = False,
) -> Path:
    """Render BusinessDocument into a styled Word (.docx) file."""
    dest = Path(output_path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Configure page margins
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    # Set default Normal style
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10)
    normal.font.color.rgb = COLOR_TEXT

    # Title block
    kicker = doc.add_paragraph()
    kicker.paragraph_format.space_after = Pt(2)
    kr = kicker.add_run("BUSINESS WORKING DOCUMENT  ·  STANDARD OPERATING PROCEDURE")
    kr.font.name = "Calibri"
    kr.font.size = Pt(8.5)
    kr.font.bold = True
    kr.font.color.rgb = COLOR_ACCENT

    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(0)
    title_p.paragraph_format.space_after = Pt(6)
    tr = title_p.add_run(biz_doc.document_title)
    tr.font.name = "Calibri"
    tr.font.size = Pt(22)
    tr.font.bold = True
    tr.font.color.rgb = COLOR_PRIMARY
    _add_bottom_border_to_paragraph(title_p, color_hex="2563EB", sz="12")

    generated_date = datetime.now().strftime("%B %d, %Y")
    meta_table = doc.add_table(rows=1, cols=3)
    meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    meta_table.autofit = False
    meta_items = [
        ("GENERATED", generated_date),
        ("SOURCE PROJECT", analysis.project_root.name),
        ("SCOPE", f"{len(analysis.modules)} workflow components"),
    ]
    for idx, (label, val) in enumerate(meta_items):
        cell = meta_table.rows[0].cells[idx]
        cell.width = Inches(2.33)
        _set_cell_shading(cell, HEX_BOX_BG)
        _set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        lr = p.add_run(f"{label}\n")
        lr.font.size = Pt(7.5)
        lr.font.bold = True
        lr.font.color.rgb = COLOR_MUTED
        vr = p.add_run(val)
        vr.font.size = Pt(9.5)
        vr.font.color.rgb = COLOR_PRIMARY

    # 1. Executive Overview & Business Objective
    _add_section_heading(doc, "1. Executive Overview")
    p_exec = doc.add_paragraph(biz_doc.executive_overview)
    p_exec.paragraph_format.space_after = Pt(8)

    obj_table = doc.add_table(rows=1, cols=1)
    obj_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    obj_cell = obj_table.rows[0].cells[0]
    obj_cell.width = Inches(7.0)
    _set_cell_shading(obj_cell, "EFF6FF")
    _set_cell_margins(obj_cell, top=90, bottom=90, left=140, right=140)
    _set_table_borders(obj_table, color="BFDBFE", sz="6")
    op = obj_cell.paragraphs[0]
    op.paragraph_format.space_after = Pt(0)
    ol = op.add_run("Business Objective: ")
    ol.font.bold = True
    ol.font.color.rgb = COLOR_PRIMARY
    ov = op.add_run(biz_doc.business_objective)
    ov.font.color.rgb = COLOR_TEXT

    # 2. End-to-End Process Flowchart
    _add_section_heading(doc, "2. End-to-End Process Flow")
    png_candidate = dest.parent / f"{dest.stem}_flowchart.png"
    rendered_png = render_mermaid_to_png(biz_doc.mermaid_flowchart, png_candidate)
    if rendered_png is not None:
        img_p = doc.add_paragraph()
        img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        img_p.paragraph_format.space_before = Pt(4)
        img_p.paragraph_format.space_after = Pt(6)
        run = img_p.add_run()
        run.add_picture(str(rendered_png), width=Inches(6.5))
    else:
        _add_fallback_step_flow(doc, biz_doc)

    # 3. Step-by-Step Operational Walkthrough
    _add_section_heading(doc, "3. Step-by-Step Operational Walkthrough")
    for step in biz_doc.process_steps:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(8)
        sp.paragraph_format.space_after = Pt(2)
        sp.paragraph_format.keep_with_next = True
        sr = sp.add_run(f"Step {step.step_number}: {step.title}")
        sr.font.size = Pt(11)
        sr.font.bold = True
        sr.font.color.rgb = COLOR_PRIMARY

        dp = doc.add_paragraph(step.description)
        dp.paragraph_format.space_after = Pt(3)

        if step.decision_points:
            for decision in step.decision_points:
                bp = doc.add_paragraph(style="List Bullet")
                bp.paragraph_format.space_after = Pt(2)
                bl = bp.add_run("Decision point: ")
                bl.font.bold = True
                bl.font.size = Pt(9.5)
                bt = bp.add_run(decision)
                bt.font.size = Pt(9.5)

        if step.systems_touched:
            sys_p = doc.add_paragraph()
            sys_p.paragraph_format.space_after = Pt(4)
            sl = sys_p.add_run("Systems / Channels: ")
            sl.font.size = Pt(9)
            sl.font.italic = True
            sl.font.color.rgb = COLOR_MUTED
            sv = sys_p.add_run(", ".join(step.systems_touched))
            sv.font.size = Pt(9)
            sv.font.color.rgb = COLOR_MUTED

    # 4. Master Business Rules Table
    _add_section_heading(doc, "4. Master Business Rules")
    if biz_doc.business_rules:
        rule_rows = [
            [
                r.rule_id,
                r.name,
                r.condition,
                r.action_taken,
                r.exception_handling,
            ]
            for r in biz_doc.business_rules
        ]
        _add_styled_table(
            doc,
            headers=["Rule ID", "Rule", "Trigger Condition", "Action Taken", "If It Fails"],
            rows=rule_rows,
            col_widths=[0.75, 1.3, 1.75, 1.65, 1.55],
        )
    else:
        doc.add_paragraph("No explicit business rules were identified.")

    # 5. Systems, Inputs & Outputs Matrix
    _add_section_heading(doc, "5. Systems, Inputs & Outputs")
    if biz_doc.systems_and_data:
        io_rows = [
            [s.name, s.direction, s.format_or_channel, s.purpose]
            for s in biz_doc.systems_and_data
        ]
        _add_styled_table(
            doc,
            headers=["Name", "Direction", "Format / Channel", "Purpose"],
            rows=io_rows,
            col_widths=[1.7, 0.9, 1.6, 2.8],
        )
    else:
        doc.add_paragraph("No external inputs or outputs were recorded.")

    # 6. Exception & Escalation Guide
    _add_section_heading(doc, "6. Exception & Escalation Guide")
    doc.add_paragraph(biz_doc.exception_and_escalation_guide)

    # 7. Assumptions & Limitations
    if biz_doc.assumptions_and_limits:
        _add_section_heading(doc, "7. Assumptions & Limitations")
        for item in biz_doc.assumptions_and_limits:
            ap = doc.add_paragraph(item, style="List Bullet")
            ap.paragraph_format.space_after = Pt(2)

    # 8. Glossary
    if biz_doc.glossary:
        _add_section_heading(doc, "8. Glossary")
        gloss_rows = [[g.term, g.definition] for g in biz_doc.glossary]
        _add_styled_table(
            doc,
            headers=["Term", "Plain-English Definition"],
            rows=gloss_rows,
            col_widths=[1.9, 5.1],
        )

    # Optional Technical Appendix
    if include_tech_appendix:
        doc.add_page_break()
        _add_section_heading(doc, "Appendix A: Technical Traceability")
        intro = doc.add_paragraph(
            "This optional appendix maps business rules and operational components "
            "back to their underlying source scripts for audit and maintenance teams."
        )
        intro.paragraph_format.space_after = Pt(6)

        if biz_doc.business_rules:
            trace_rows = [
                [r.rule_id, r.name, r.source_module] for r in biz_doc.business_rules
            ]
            _add_styled_table(
                doc,
                headers=["Rule ID", "Business Rule", "Source Script"],
                rows=trace_rows,
                col_widths=[0.9, 3.1, 3.0],
            )

        if module_summaries:
            mod_rows = [
                [m.module_path, m.plain_summary] for m in module_summaries
            ]
            _add_styled_table(
                doc,
                headers=["Source Script", "Component Summary"],
                rows=mod_rows,
                col_widths=[2.4, 4.6],
            )

        hier_p = doc.add_paragraph()
        hier_label = hier_p.add_run("Component Execution Order\n")
        hier_label.font.bold = True
        hier_label.font.size = Pt(10)
        hier_body = hier_p.add_run(analysis.format_hierarchy())
        hier_body.font.name = "Consolas"
        hier_body.font.size = Pt(8.5)
        hier_body.font.color.rgb = COLOR_MUTED

    doc.save(str(dest))
    return dest
