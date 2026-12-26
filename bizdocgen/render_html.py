"""Stage 4b: Self-contained minimal HTML renderer using Jinja2."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Template

from .analyzer import ProjectAnalysis
from .schemas import BusinessDocument, ModuleBusinessLogic

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{{ doc.document_title }}</title>
  <style>
    :root {
      --bg: #ffffff;
      --surface: #f8fafc;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --accent: #2563eb;
      --accent-soft: #eff6ff;
      --header-bg: #1e293b;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      color: var(--text);
      background: var(--bg);
      line-height: 1.6;
      font-size: 14.5px;
    }

    .layout {
      display: grid;
      grid-template-columns: 240px minmax(0, 1fr);
      max-width: 1200px;
      margin: 0 auto;
      min-height: 100vh;
    }

    aside.toc {
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-y: auto;
      padding: 28px 20px;
      border-right: 1px solid var(--border);
      background: var(--surface);
    }

    .toc-brand {
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 16px;
    }

    .toc nav a {
      display: block;
      padding: 6px 8px;
      margin-bottom: 2px;
      font-size: 13px;
      color: var(--muted);
      text-decoration: none;
      border-radius: 4px;
    }

    .toc nav a:hover {
      background: #e2e8f0;
      color: var(--text);
    }

    .print-btn {
      margin-top: 20px;
      width: 100%;
      padding: 8px 12px;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--text);
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 6px;
      cursor: pointer;
    }

    .print-btn:hover {
      border-color: var(--accent);
      color: var(--accent);
    }

    main {
      padding: 40px 48px 64px;
      max-width: 920px;
    }

    header.doc-header {
      border-bottom: 2px solid var(--accent);
      padding-bottom: 18px;
      margin-bottom: 28px;
    }

    .kicker {
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent);
      margin-bottom: 6px;
    }

    h1 {
      font-size: 28px;
      line-height: 1.25;
      margin: 0 0 12px;
      color: var(--header-bg);
    }

    .meta-row {
      display: flex;
      flex-wrap: wrap;
      gap: 24px;
      font-size: 12.5px;
      color: var(--muted);
    }

    .meta-row strong {
      color: var(--text);
      font-weight: 600;
    }

    section {
      margin-bottom: 34px;
      scroll-margin-top: 24px;
    }

    h2 {
      font-size: 18px;
      color: var(--header-bg);
      border-bottom: 1px solid var(--border);
      padding-bottom: 6px;
      margin: 0 0 14px;
    }

    h3 {
      font-size: 15px;
      color: var(--header-bg);
      margin: 18px 0 6px;
    }

    p {
      margin: 0 0 12px;
    }

    .callout {
      background: var(--accent-soft);
      border-left: 3px solid var(--accent);
      padding: 12px 16px;
      border-radius: 4px;
      margin: 14px 0;
    }

    .diagram-box {
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 18px;
      background: #ffffff;
      overflow-x: auto;
      text-align: center;
    }

    .step-card {
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 14px 18px;
      margin-bottom: 12px;
      background: #ffffff;
    }

    .step-meta {
      font-size: 12px;
      color: var(--muted);
      margin-top: 8px;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      margin: 10px 0 16px;
      font-size: 13px;
    }

    th, td {
      text-align: left;
      vertical-align: top;
      padding: 9px 10px;
      border-bottom: 1px solid var(--border);
    }

    thead th {
      background: var(--header-bg);
      color: #ffffff;
      font-weight: 600;
      font-size: 12px;
      letter-spacing: 0.02em;
    }

    tbody tr:nth-child(even) {
      background: var(--surface);
    }

    .rule-id {
      font-weight: 700;
      white-space: nowrap;
      color: var(--header-bg);
    }

    ul.clean-list {
      padding-left: 20px;
      margin: 6px 0 12px;
    }

    ul.clean-list li {
      margin-bottom: 5px;
    }

    pre.hierarchy {
      background: var(--surface);
      border: 1px solid var(--border);
      padding: 12px;
      border-radius: 6px;
      font-size: 12px;
      overflow-x: auto;
    }

    @media (max-width: 820px) {
      .layout {
        grid-template-columns: 1fr;
      }
      aside.toc {
        position: static;
        height: auto;
        border-right: none;
        border-bottom: 1px solid var(--border);
      }
      main {
        padding: 24px 20px 48px;
      }
    }

    @media print {
      aside.toc, .print-btn {
        display: none !important;
      }
      .layout {
        display: block;
      }
      main {
        max-width: none;
        padding: 0;
      }
      .step-card, table, .diagram-box {
        break-inside: avoid;
      }
      section {
        margin-bottom: 22px;
      }
    }
  </style>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
</head>
<body>
  <div class="layout">
    <aside class="toc">
      <div class="toc-brand">Contents</div>
      <nav>
        <a href="#overview">1. Executive Overview</a>
        <a href="#flowchart">2. Process Flow</a>
        <a href="#walkthrough">3. Operational Walkthrough</a>
        <a href="#rules">4. Master Business Rules</a>
        <a href="#systems">5. Systems &amp; Data</a>
        <a href="#exceptions">6. Exception Guide</a>
        {% if doc.assumptions_and_limits %}
        <a href="#assumptions">7. Assumptions &amp; Limits</a>
        {% endif %}
        {% if doc.glossary %}
        <a href="#glossary">8. Glossary</a>
        {% endif %}
        {% if include_tech_appendix %}
        <a href="#appendix">Appendix: Traceability</a>
        {% endif %}
      </nav>
      <button class="print-btn" type="button" onclick="window.print()">Print / Save as PDF</button>
    </aside>

    <main>
      <header class="doc-header">
        <div class="kicker">Business Working Document &middot; Standard Operating Procedure</div>
        <h1>{{ doc.document_title }}</h1>
        <div class="meta-row">
          <span><strong>Generated:</strong> {{ generated_date }}</span>
          <span><strong>Project:</strong> {{ project_name }}</span>
          <span><strong>Components:</strong> {{ component_count }}</span>
        </div>
      </header>

      <section id="overview">
        <h2>1. Executive Overview</h2>
        <p>{{ doc.executive_overview }}</p>
        <div class="callout">
          <strong>Business Objective:</strong> {{ doc.business_objective }}
        </div>
      </section>

      <section id="flowchart">
        <h2>2. End-to-End Process Flow</h2>
        <div class="diagram-box">
          <pre class="mermaid">{{ doc.mermaid_flowchart }}</pre>
        </div>
      </section>

      <section id="walkthrough">
        <h2>3. Step-by-Step Operational Walkthrough</h2>
        {% for step in doc.process_steps %}
        <div class="step-card">
          <h3>Step {{ step.step_number }}: {{ step.title }}</h3>
          <p>{{ step.description }}</p>
          {% if step.decision_points %}
          <ul class="clean-list">
            {% for dp in step.decision_points %}
            <li><strong>Decision point:</strong> {{ dp }}</li>
            {% endfor %}
          </ul>
          {% endif %}
          {% if step.systems_touched %}
          <div class="step-meta"><strong>Systems / Channels:</strong> {{ step.systems_touched | join(", ") }}</div>
          {% endif %}
        </div>
        {% endfor %}
      </section>

      <section id="rules">
        <h2>4. Master Business Rules</h2>
        {% if doc.business_rules %}
        <table>
          <thead>
            <tr>
              <th>Rule ID</th>
              <th>Rule</th>
              <th>Trigger Condition</th>
              <th>Action Taken</th>
              <th>If It Fails</th>
            </tr>
          </thead>
          <tbody>
            {% for r in doc.business_rules %}
            <tr>
              <td class="rule-id">{{ r.rule_id }}</td>
              <td>{{ r.name }}</td>
              <td>{{ r.condition }}</td>
              <td>{{ r.action_taken }}</td>
              <td>{{ r.exception_handling }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
        {% else %}
        <p>No explicit business rules were identified.</p>
        {% endif %}
      </section>

      <section id="systems">
        <h2>5. Systems, Inputs &amp; Outputs</h2>
        {% if doc.systems_and_data %}
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Direction</th>
              <th>Format / Channel</th>
              <th>Purpose</th>
            </tr>
          </thead>
          <tbody>
            {% for s in doc.systems_and_data %}
            <tr>
              <td><strong>{{ s.name }}</strong></td>
              <td>{{ s.direction }}</td>
              <td>{{ s.format_or_channel }}</td>
              <td>{{ s.purpose }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
        {% else %}
        <p>No external inputs or outputs were recorded.</p>
        {% endif %}
      </section>

      <section id="exceptions">
        <h2>6. Exception &amp; Escalation Guide</h2>
        <p>{{ doc.exception_and_escalation_guide }}</p>
      </section>

      {% if doc.assumptions_and_limits %}
      <section id="assumptions">
        <h2>7. Assumptions &amp; Limitations</h2>
        <ul class="clean-list">
          {% for item in doc.assumptions_and_limits %}
          <li>{{ item }}</li>
          {% endfor %}
        </ul>
      </section>
      {% endif %}

      {% if doc.glossary %}
      <section id="glossary">
        <h2>8. Glossary</h2>
        <table>
          <thead>
            <tr>
              <th>Term</th>
              <th>Plain-English Definition</th>
            </tr>
          </thead>
          <tbody>
            {% for g in doc.glossary %}
            <tr>
              <td><strong>{{ g.term }}</strong></td>
              <td>{{ g.definition }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </section>
      {% endif %}

      {% if include_tech_appendix %}
      <section id="appendix">
        <h2>Appendix A: Technical Traceability</h2>
        <p>Maps business rules and workflow summaries back to exact source scripts for audit and maintenance teams.</p>
        {% if doc.business_rules %}
        <table>
          <thead>
            <tr>
              <th>Rule ID</th>
              <th>Business Rule</th>
              <th>Source Script</th>
            </tr>
          </thead>
          <tbody>
            {% for r in doc.business_rules %}
            <tr>
              <td class="rule-id">{{ r.rule_id }}</td>
              <td>{{ r.name }}</td>
              <td><code>{{ r.source_module }}</code></td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
        {% endif %}
        {% if module_summaries %}
        <table>
          <thead>
            <tr>
              <th>Source Script</th>
              <th>Component Summary</th>
            </tr>
          </thead>
          <tbody>
            {% for m in module_summaries %}
            <tr>
              <td><code>{{ m.module_path }}</code></td>
              <td>{{ m.plain_summary }}</td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
        {% endif %}
        <h3>Component Execution Order</h3>
        <pre class="hierarchy">{{ hierarchy }}</pre>
      </section>
      {% endif %}
    </main>
  </div>
  <script>
    if (window.mermaid) {
      mermaid.initialize({
        startOnLoad: true,
        theme: "base",
        themeVariables: {
          fontFamily: "Segoe UI, Roboto, Arial, sans-serif",
          primaryColor: "#EEF2F6",
          primaryBorderColor: "#334155",
          primaryTextColor: "#0F172A",
          lineColor: "#475569"
        }
      });
    }
  </script>
</body>
</html>
"""


def render_html(
    biz_doc: BusinessDocument,
    analysis: ProjectAnalysis,
    output_path: str | Path,
    *,
    module_summaries: list[ModuleBusinessLogic] | None = None,
    include_tech_appendix: bool = False,
) -> Path:
    """Render BusinessDocument into a single self-contained HTML file."""
    dest = Path(output_path).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)

    template = Template(HTML_TEMPLATE)
    rendered = template.render(
        doc=biz_doc,
        generated_date=datetime.now().strftime("%B %d, %Y"),
        project_name=analysis.project_root.name,
        component_count=len(analysis.modules),
        include_tech_appendix=include_tech_appendix,
        module_summaries=module_summaries or [],
        hierarchy=analysis.format_hierarchy(),
    )
    dest.write_text(rendered, encoding="utf-8")
    return dest
