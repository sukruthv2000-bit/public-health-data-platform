from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = PROJECT_ROOT / "docs"
OUTPUT_PATH = DOCS_DIR / "Public_Health_Data_Engineering_Project.docx"


COLORS = {
    "heading": RGBColor(0x2E, 0x74, 0xB5),
    "heading_dark": RGBColor(0x1F, 0x4D, 0x78),
    "muted": RGBColor(0x66, 0x66, 0x66),
    "table_header": "F2F4F7",
    "border": "A6A6A6",
}


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin_name, value in {"top": top, "start": start, "bottom": bottom, "end": end}.items():
        node = tc_mar.find(qn(f"w:{margin_name}"))
        if node is None:
            node = OxmlElement(f"w:{margin_name}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        tag = OxmlElement(f"w:{edge}")
        tag.set(qn("w:val"), "single")
        tag.set(qn("w:sz"), "4")
        tag.set(qn("w:space"), "0")
        tag.set(qn("w:color"), COLORS["border"])
        borders.append(tag)


def style_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Inches(1)
    section.right_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    paragraph_format = normal.paragraph_format
    paragraph_format.space_before = Pt(0)
    paragraph_format.space_after = Pt(6)
    paragraph_format.line_spacing = 1.10

    for style_name, size, color, before, after in [
        ("Heading 1", 16, COLORS["heading"], 16, 8),
        ("Heading 2", 13, COLORS["heading"], 12, 6),
        ("Heading 3", 12, COLORS["heading_dark"], 8, 4),
    ]:
        style = document.styles[style_name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = color
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)


def add_title_page(document: Document) -> None:
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = title.add_run("Public Health Data Engineering Platform")
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(26)
    run.font.color.rgb = COLORS["heading_dark"]

    subtitle = document.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(18)
    run = subtitle.add_run(
        "End-to-end lakehouse pipeline for CDC-style health analytics using Python, PySpark, Great Expectations, Airflow, DuckDB, and Streamlit."
    )
    run.font.size = Pt(12)
    run.font.color.rgb = COLORS["muted"]

    summary = document.add_table(rows=1, cols=4)
    summary.alignment = WD_TABLE_ALIGNMENT.CENTER
    summary.autofit = False
    for idx, width in enumerate([1.45, 1.45, 1.45, 1.75]):
        summary.columns[idx].width = Inches(width)
    labels = [
        ("Fact rows", "9,349"),
        ("Cases", "183,490"),
        ("Conditions", "5"),
        ("Report window", "2026-02-01 to 2026-05-31"),
    ]
    for cell, (label, value) in zip(summary.rows[0].cells, labels):
        set_cell_shading(cell, "F2F4F7")
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        value_run = p.add_run(value + "\n")
        value_run.bold = True
        value_run.font.size = Pt(14)
        label_run = p.add_run(label)
        label_run.font.size = Pt(9)
        label_run.font.color.rgb = COLORS["muted"]
    set_table_borders(summary)

    document.add_paragraph()
    document.add_paragraph("Prepared as a local, reproducible portfolio-grade data engineering project.")
    document.add_page_break()


def add_bullets(document: Document, items: list[str]) -> None:
    for item in items:
        paragraph = document.add_paragraph(style="List Bullet")
        paragraph.paragraph_format.left_indent = Inches(0.5)
        paragraph.paragraph_format.first_line_indent = Inches(-0.25)
        paragraph.paragraph_format.space_after = Pt(8)
        paragraph.add_run(item)


def add_table(document: Document, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    for idx, width in enumerate(widths):
        table.columns[idx].width = Inches(width)

    for idx, header in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, COLORS["table_header"])
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        run = cell.paragraphs[0].add_run(header)
        run.bold = True

    for row in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(row):
            cell = cells[idx]
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cell.paragraphs[0].add_run(value)


def add_footer(document: Document) -> None:
    section = document.sections[0]
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = footer.add_run("Public Health Data Engineering Platform")
    run.font.size = Pt(9)
    run.font.color.rgb = COLORS["muted"]


def build_document() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    document = Document()
    style_document(document)
    add_footer(document)
    add_title_page(document)

    document.add_heading("1. Executive Summary", level=1)
    document.add_paragraph(
        "This project implements a production-style local data platform for public health analytics. It simulates a CDC-style disease surveillance and chronic disease indicator feed, stores raw and transformed data in a bronze/silver/gold Parquet lake, validates quality gates, transforms data with PySpark, loads a DuckDB dimensional warehouse, and exposes both SQL analytics and an interactive Streamlit dashboard."
    )
    add_bullets(
        document,
        [
            "Purpose: demonstrate a complete, reproducible data engineering workflow for health analytics.",
            "Dataset: simulated public-health records modeled after CDC open data fields.",
            "Runtime: local Python stack with PySpark, Great Expectations, DuckDB, Airflow DAG code, and Streamlit.",
            "Outcome: an analytical star schema and dashboard for disease trends, demographic breakdowns, geography, severity, and data health.",
        ],
    )

    document.add_heading("2. Architecture", level=1)
    document.add_paragraph(
        "The system follows a lakehouse pattern. Raw batch and simulated streaming events enter the bronze layer, Spark produces cleaned silver events and aggregated gold metrics, Great Expectations validates each stage, and DuckDB exposes a star schema for downstream analytics."
    )
    add_table(
        document,
        ["Layer", "Component", "Responsibility"],
        [
            ["Ingestion", "Python simulator", "Creates historical batch records and a streaming micro-batch source."],
            ["Bronze", "Parquet data lake", "Stores raw records with source metadata and ingestion mode."],
            ["Silver", "PySpark ETL", "Standardizes types, removes duplicates, handles nulls, and corrects invalid counts."],
            ["Gold", "PySpark ELT", "Builds daily health metrics with rates per 100,000 and severity ratios."],
            ["Quality", "Great Expectations", "Validates uniqueness, non-null keys, positive populations, and metric constraints."],
            ["Warehouse", "DuckDB", "Publishes fact and dimension tables in a local star schema."],
            ["Analytics", "SQL + Streamlit", "Supports repeatable SQL questions and interactive dashboard exploration."],
            ["Orchestration", "Airflow DAG", "Schedules the workflow with retries and a failure callback."],
        ],
        [1.1, 1.6, 3.8],
    )

    document.add_heading("3. Data Model", level=1)
    document.add_paragraph(
        "The warehouse uses a star schema optimized for analytical questions across time, geography, demographics, and condition."
    )
    add_table(
        document,
        ["Table", "Type", "Rows", "Description"],
        [
            ["fact_health_daily", "Fact", "9,349", "Daily cases, hospitalizations, deaths, population exposure, and calculated rates."],
            ["dim_date", "Dimension", "120", "Calendar date, year, month, quarter, and year-month attributes."],
            ["dim_location", "Dimension", "20", "State and county geography."],
            ["dim_demographic", "Dimension", "15", "Age group and sex combinations."],
            ["dim_condition", "Dimension", "5", "Tracked public health conditions."],
        ],
        [1.65, 0.8, 0.75, 3.3],
    )

    document.add_heading("4. Pipeline Stages", level=1)
    document.add_heading("4.1 Ingestion", level=2)
    document.add_paragraph(
        "The ingestion module writes both historical batch records and a simulated streaming micro-batch to bronze Parquet. Each record includes event ID, report date, event timestamp, location, demographics, condition, counts, source, ingestion mode, and ingestion timestamp."
    )
    document.add_heading("4.2 Transformation", level=2)
    document.add_paragraph(
        "PySpark cleaning logic drops duplicate event IDs, standardizes text fields, casts types, removes invalid population rows, fills missing case counts with zero, and enforces logical metric constraints such as deaths not exceeding hospitalizations."
    )
    document.add_heading("4.3 Quality Gates", level=2)
    add_bullets(
        document,
        [
            "Bronze: event IDs and report dates must be present; ingestion mode must be batch or stream.",
            "Silver: event IDs must be unique; counts must be non-negative; population must be positive.",
            "Gold: analytical keys must be unique; rates must be non-negative; case fatality rate must stay between 0 and 1.",
        ],
    )
    document.add_heading("4.4 Warehouse Load", level=2)
    document.add_paragraph(
        "The warehouse loader reads gold Parquet and rebuilds DuckDB staging, dimension, and fact tables. Indexes are added on fact date and condition keys for common analytical access paths."
    )

    document.add_heading("5. Dashboard Enhancements", level=1)
    document.add_paragraph(
        "The Streamlit dashboard now acts as an analytics command center rather than a basic chart page. It queries DuckDB directly and uses sidebar filters to control every visual."
    )
    add_bullets(
        document,
        [
            "Filters: report date range, state, condition, age group, and sex.",
            "Overview: KPI cards, monthly condition mix, and total cases by condition.",
            "Trends: selectable line chart for cases, hospitalizations, or deaths.",
            "Geography: state-level and county-level case-rate rankings.",
            "Demographics: age group and sex breakdowns with rate table.",
            "Severity: hospitalization and case fatality ratios by condition.",
            "Data Health: table counts and anomaly smoke checks for negative or impossible metrics.",
            "Export: CSV download of filtered analytical rows.",
        ],
    )

    document.add_heading("6. Operations", level=1)
    add_table(
        document,
        ["Task", "Command"],
        [
            ["Activate environment", "source .venv/bin/activate"],
            ["Run full pipeline", "make pipeline"],
            ["Run tests", "make test"],
            ["Launch dashboard", "make dashboard"],
            ["Run severity SQL", "duckdb warehouse/health_analytics.duckdb < sql/05_condition_severity.sql"],
            ["Airflow DAG test", "airflow dags test health_analytics_lakehouse_pipeline 2026-05-31"],
        ],
        [2.0, 4.25],
    )

    document.add_heading("7. Design Decisions", level=1)
    add_bullets(
        document,
        [
            "Local-first reproducibility avoids API keys, rate limits, and brittle external dependencies.",
            "Bronze/silver/gold Parquet layers preserve raw lineage while supporting efficient analytical reads.",
            "PySpark keeps transformation logic scalable and testable.",
            "DuckDB provides warehouse-style SQL locally without a server.",
            "Great Expectations turns validation into a first-class pipeline step.",
            "Streamlit remains a thin visualization layer over the warehouse rather than a separate data mart.",
        ],
    )

    document.add_heading("8. Extension Roadmap", level=1)
    add_bullets(
        document,
        [
            "Replace the simulator with a live CDC Socrata API downloader while preserving the bronze schema.",
            "Add Airflow email or Slack notifications through the failure callback.",
            "Persist Great Expectations validation artifacts for audit history.",
            "Add incremental partition loading for the gold layer and DuckDB warehouse refresh.",
            "Deploy Streamlit behind a simple authenticated internal app pattern.",
        ],
    )

    document.save(OUTPUT_PATH)
    print(OUTPUT_PATH)


if __name__ == "__main__":
    build_document()
