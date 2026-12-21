"""Clean PDF report generator for TrustLoop Risk Reports using ReportLab."""

import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.analysis import Analysis

OCEAN_BLUE = colors.HexColor("#0B2545")
OCEAN_ACCENT = colors.HexColor("#134074")
CHAMPAGNE_BG = colors.HexColor("#F7F1E5")
SLATE_BORDER = colors.HexColor("#CBD5E1")


def _esc(text: object) -> str:
    """Escape XML special characters for ReportLab Paragraph."""
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def render_analysis_pdf(analysis: Analysis) -> bytes:
    """Render an Analysis + RiskReport + AgentRuns into a clean PDF byte stream."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"TrustLoop Risk Report - {analysis.id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TrustLoopTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=OCEAN_BLUE,
        spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "TrustLoopH2",
        parent=styles["Heading2"],
        fontSize=11.5,
        textColor=OCEAN_ACCENT,
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "TrustLoopBody",
        parent=styles["BodyText"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
    )
    small_style = ParagraphStyle(
        "TrustLoopSmall",
        parent=styles["BodyText"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#475569"),
    )

    report = analysis.risk_report
    provenance = (report.provenance_summary if report else {}) or {}

    story = [
        Paragraph("TrustLoop — Financial Security Risk Report", title_style),
        Paragraph(
            _esc(report.title if report else f"Analysis {analysis.id}"),
            body_style,
        ),
        Spacer(1, 6),
    ]

    summary_rows = [
        ["Analysis ID", str(analysis.id)],
        ["Module", analysis.module.replace("_", " ").title()],
        ["Overall Risk Score", f"{float(analysis.overall_score or 0):.1f} / 100"],
        ["Risk Category", str(analysis.risk_level or "unknown").upper()],
        ["Confidence", f"{round(float(analysis.confidence or 0) * 100)}%"],
        ["Verification Status", str(provenance.get("verification_status", "unverified"))],
        ["AI Mode", str(analysis.ai_mode)],
        ["Created (UTC)", analysis.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")],
    ]
    meta_table = Table(summary_rows, colWidths=[45 * mm, 125 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), CHAMPAGNE_BG),
                ("TEXTCOLOR", (0, 0), (0, -1), OCEAN_BLUE),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    if report:
        story.append(Paragraph("Executive Summary", h2_style))
        story.append(Paragraph(_esc(report.executive_summary), body_style))

        missing_info = provenance.get("missing_information") or []
        if missing_info:
            story.append(Paragraph("Unavailable / Missing Information", h2_style))
            for item in missing_info:
                story.append(Paragraph(f"• {_esc(item)}", small_style))

        if report.recommendations:
            story.append(Paragraph("Evidence-Backed Recommendations", h2_style))
            for rec in report.recommendations:
                story.append(
                    Paragraph(
                        f"• <b>{_esc(rec.get('title'))}</b>: {_esc(rec.get('detail'))}",
                        body_style,
                    )
                )

        if report.limitations:
            story.append(Paragraph("Analytical Limitations", h2_style))
            for lim in report.limitations:
                story.append(Paragraph(f"• {_esc(lim)}", small_style))

    if analysis.agent_runs:
        story.append(Paragraph("Multi-Agent Execution Breakdown", h2_style))
        agent_rows = [["Agent", "Status", "Score", "Conf.", "Source", "Time"]]
        for run in analysis.agent_runs:
            agent_rows.append(
                [
                    _esc(run.agent_name),
                    _esc(run.status),
                    f"{run.risk_contribution:.1f}",
                    f"{round(run.confidence * 100)}%",
                    _esc(run.data_source[:28]),
                    f"{run.execution_ms} ms",
                ]
            )
        agent_table = Table(
            agent_rows,
            colWidths=[48 * mm, 20 * mm, 16 * mm, 14 * mm, 52 * mm, 20 * mm],
        )
        agent_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), OCEAN_BLUE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_BORDER),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(agent_table)

    doc.build(story)
    return buffer.getvalue()
