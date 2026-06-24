from src.diagram import LineageNode, LineageEdge, render_standalone_html, render_topdown_mermaid


def test_render_topdown_mermaid_greys_out_nodes():
    nodes = [
        LineageNode(id="src_table", label="SRC: source_table", node_type="source"),
        LineageNode(id="cte_rare", label="CTE: rare_cte", greyed=True, node_type="cte"),
        LineageNode(id="final", label="FINAL: result", node_type="target"),
    ]
    edges = [
        LineageEdge(source="src_table", target="cte_rare"),
        LineageEdge(source="cte_rare", target="final", dashed=True),
    ]

    output = render_topdown_mermaid(nodes, edges)

    assert "graph LR" in output  # LR is the new default orientation
    # Each node type uses a distinct Mermaid shape; labels are quoted so
    # special chars (<br/>, brackets, =) don't trip Mermaid's parser.
    assert 'src_table[("SRC: source_table")]' in output  # cylinder for source
    assert 'cte_rare("CTE: rare_cte")' in output  # rounded for CTE
    assert 'final[["FINAL: result"]]' in output  # double-bordered for target
    assert "cte_rare -.-> final" in output
    # Per-type classDefs are emitted for each type actually present
    assert "classDef source" in output
    assert "classDef target" in output
    # Greyed nodes get the greyed override (don't get per-type class so colors don't fight)
    assert "classDef greyed" in output
    assert "class cte_rare greyed" in output


def test_render_topdown_mermaid_destination_types():
    nodes = [
        LineageNode(id="src_a", label="SRC: a", node_type="source"),
        LineageNode(id="dest_v", label="VIEW: v", node_type="view"),
        LineageNode(id="dest_t", label="TEMP: t", node_type="temp"),
    ]
    edges = [
        LineageEdge(source="src_a", target="dest_v"),
        LineageEdge(source="src_a", target="dest_t"),
    ]
    output = render_topdown_mermaid(nodes, edges)
    assert 'dest_v[/"VIEW: v"/]' in output  # parallelogram for view
    assert 'dest_t{{"TEMP: t"}}' in output  # hexagon for temp
    assert "classDef view" in output
    assert "classDef temp" in output


def test_render_standalone_html_embeds_mermaid_and_controls():
    mermaid_source = "graph LR\n  a[A] --> b[B]"
    html = render_standalone_html(
        mermaid_source,
        title="q07.sql",
        stats_text="2 source tables · 0 CTEs · LR layout",
    )

    assert "<!doctype html>" in html
    assert "q07.sql" in html
    assert "2 source tables" in html
    assert "mermaid.min.js" in html
    assert "graph LR" in html
    assert "zoomIn" in html and "zoomOut" in html and "resetZoom" in html
    # Mermaid source must be embedded inside the diagram div (HTML-escaped)
    assert 'id="diagram"' in html
