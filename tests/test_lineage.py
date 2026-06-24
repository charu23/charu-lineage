from pathlib import Path

from src.lineage import extract_lineage_from_sql, render_lineage_report


def test_extract_lineage_basic():
    sql = """
    WITH customer_orders AS (
        SELECT c.c_cust_id, o.o_ord_key
        FROM cust_mstr AS c
        JOIN ord_hdr_dtl AS o ON c.c_cust_id = o.o_cust_key
    )
    SELECT co.c_cust_id FROM customer_orders AS co;
    """

    nodes, edges = extract_lineage_from_sql(sql)

    assert any(node.label == "SRC: cust_mstr" for node in nodes)
    assert any(node.label == "CTE: customer_orders" for node in nodes)
    assert any(edge.source == "src_cust_mstr" and edge.target == "cte_customer_orders" for edge in edges)
    assert any(edge.source == "cte_customer_orders" and edge.target == "final_result" for edge in edges)


def test_render_lineage_report(tmp_path: Path):
    sql_path = tmp_path / "q01.sql"
    sql_path.write_text(
        """
        WITH customer_orders AS (
            SELECT c.c_cust_id, o.o_ord_key
            FROM cust_mstr AS c
            JOIN ord_hdr_dtl AS o ON c.c_cust_id = o.o_cust_key
        )
        SELECT co.c_cust_id FROM customer_orders AS co;
        """
    )

    output_dir = tmp_path / "lineage"
    report = render_lineage_report(sql_path, output_dir)
    content = report.readme_path.read_text()

    assert report.readme_path.exists()
    assert report.readme_path.name == "README.md"
    assert report.diagram_mmd_path.exists()
    assert report.diagram_html_path.exists()
    assert report.diagram_html_path.name == "diagram.html"
    assert report.sources >= 1
    assert report.ctes >= 1
    assert report.layout == "LR"  # LR is the new default; webapp/CLI can override
    assert "Business rules" in content
    assert "## Lineage diagram" in content
    assert "diagram.mmd" in content
    assert "mermaid.live" in content
    assert "```mermaid" in content

    html = report.diagram_html_path.read_text()
    assert "mermaid.min.js" in html
    assert "graph TD" in html or "graph " in html
    assert "zoomIn" in html

    summary = report.summary_line
    assert "source" in summary
    assert "CTE" in summary
    assert "diagram.html" in summary

    assert report.open_html_command.startswith("open ")
    assert report.open_html_command.endswith("/diagram.html")
    assert report.open_readme_command.startswith("open ")
    assert report.open_readme_command.endswith("/README.md")
