from dataclasses import dataclass
from html import escape
from typing import Iterable, List, Optional


NODE_TYPES = ("source", "cte", "target", "view", "temp")

# Mermaid shape brackets per node type. The inner pair wraps the label in
# double-quotes so labels with brackets, <br/>, =, <, >, etc. don't trip
# Mermaid's parser.
_SHAPES = {
    "source": ('[("', '")]'),
    "cte":    ('("', '")'),
    "target": ('[["', '"]]'),
    "view":   ('[/"', '"/]'),
    "temp":   ('{{"', '"}}'),
}

# Dark-theme-friendly fill/stroke/text colors per type. Tuned for WCAG AA
# contrast and deuteranopia safety:
# - CTE moved off purple so it doesn't fight the purple edge accent
# - View pushed to cyan-blue so it doesn't read as "target" for colorblind users
# - Source blue stays as the primary blue anchor
_STYLES = {
    "source": "fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE",
    "cte":    "fill:#374151,stroke:#9CA3AF,color:#F3F4F6",
    "target": "fill:#065F46,stroke:#3DDC97,color:#D1FAE5",
    "view":   "fill:#155E75,stroke:#22D3EE,color:#CFFAFE",
    "temp":   "fill:#92400E,stroke:#F59E0B,color:#FEF3C7",
}

# Display title for each subgraph section
_SUBGRAPH_TITLES = {
    "source": "Sources",
    "cte":    "Intermediate (CTEs)",
    "target": "Target tables",
    "view":   "Views",
    "temp":   "Temp tables",
}

# Subtle dark fill for the subgraph container so the boundary is visible without overwhelming
_SUBGRAPH_STYLE = "fill:#16181D,stroke:#2A2D33,color:#8A8C93"


@dataclass
class LineageNode:
    id: str
    label: str
    greyed: bool = False
    node_type: str = "source"


@dataclass
class LineageEdge:
    source: str
    target: str
    dashed: bool = False
    label: str = ""


def _format_label(label: str) -> str:
    return label.replace("\n", "\\n")


def render_topdown_mermaid(
    nodes: Iterable[LineageNode],
    edges: Iterable[LineageEdge],
    graph_title: Optional[str] = None,
    graph_type: str = "LR",
) -> str:
    """Render a Mermaid lineage diagram with nodes grouped into subgraph sections
    by type, straight (non-curved) edges, and configurable orientation."""
    nodes = list(nodes)
    graph_type = graph_type.upper()
    if graph_type not in {"TD", "LR", "RL", "BT"}:
        graph_type = "LR"

    # curve:linear → straight edges instead of Mermaid's default bezier curves
    lines: List[str] = [
        "%%{init: {'flowchart': {'curve': 'linear'}}}%%",
        f"graph {graph_type}",
    ]

    if graph_title:
        lines.append(f"  %% {graph_title}")

    # One subgraph per node type, in flow order (left → right under LR)
    subgraph_ids: List[str] = []
    for type_name in NODE_TYPES:
        type_nodes = [n for n in nodes if n.node_type == type_name]
        if not type_nodes:
            continue
        sg_id = f"sg_{type_name}"
        subgraph_ids.append(sg_id)
        title = _SUBGRAPH_TITLES[type_name]
        lines.append(f'  subgraph {sg_id} ["{title}"]')
        lines.append(f"    direction {graph_type}")
        for node in type_nodes:
            label = _format_label(node.label)
            open_b, close_b = _SHAPES.get(node.node_type, ('["', '"]'))
            lines.append(f"    {node.id}{open_b}{label}{close_b}")
        lines.append("  end")

    for edge in edges:
        arrow = "-.->" if edge.dashed else "-->"
        if edge.label:
            # Quote edge labels too — they often contain '=' and '.'
            label = f'|"{edge.label}"|'
            lines.append(f"  {edge.source} {arrow}{label} {edge.target}")
        else:
            lines.append(f"  {edge.source} {arrow} {edge.target}")

    lines.append("")

    # Per-type node coloring (skip greyed — those get the override below)
    for type_name in NODE_TYPES:
        ids = [n.id for n in nodes if n.node_type == type_name and not n.greyed]
        if not ids:
            continue
        lines.append(f"  classDef {type_name} {_STYLES[type_name]};")
        lines.append(f"  class {','.join(ids)} {type_name};")

    greyed_nodes = [node.id for node in nodes if node.greyed]
    if greyed_nodes:
        classes = ",".join(greyed_nodes)
        # In-palette greyed (was a bright light swatch that looked broken in dark theme)
        lines.append("  classDef greyed fill:#1F2024,stroke:#3A3D44,color:#5A5D64;")
        lines.append(f"  class {classes} greyed;")

    # Subtle styling for the subgraph containers themselves
    if subgraph_ids:
        lines.append(f"  classDef section {_SUBGRAPH_STYLE};")
        lines.append(f"  class {','.join(subgraph_ids)} section;")

    return "\n".join(lines)


_STANDALONE_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} — lineage</title>
  <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
  <style>
    :root {{
      --bg: #0A0A0B; --surface: #121316; --border: #1F2024;
      --text: #E6E7EA; --text-muted: #8A8C93; --accent: #7C5CFF;
    }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); }}
    .topbar {{ display: flex; align-items: center; justify-content: space-between; padding: 12px 20px; border-bottom: 1px solid var(--border); position: sticky; top: 0; background: var(--bg); z-index: 10; }}
    .title {{ font-weight: 600; font-size: 14px; }}
    .stats {{ color: var(--text-muted); font-size: 12px; margin-top: 2px; }}
    .controls {{ display: flex; gap: 6px; }}
    .controls button {{ background: var(--surface); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 10px; font-size: 13px; cursor: pointer; min-width: 40px; }}
    .controls button:hover {{ border-color: var(--accent); color: var(--accent); }}
    .canvas {{ padding: 24px; overflow: auto; height: calc(100vh - 60px); }}
    .mermaid {{ transform-origin: top left; transition: transform 0.1s ease; }}
  </style>
</head>
<body>
  <div class="topbar">
    <div>
      <div class="title">{title}</div>
      <div class="stats">{stats}</div>
    </div>
    <div class="controls">
      <button onclick="zoomOut()" title="Zoom out">−</button>
      <button onclick="resetZoom()" title="Reset zoom">100%</button>
      <button onclick="zoomIn()" title="Zoom in">+</button>
    </div>
  </div>
  <div class="canvas">
    <div class="mermaid" id="diagram">{mermaid_source}</div>
  </div>
  <script>
    mermaid.initialize({{
      startOnLoad: true,
      theme: 'dark',
      themeVariables: {{ primaryColor: '#7C5CFF', primaryTextColor: '#E6E7EA', lineColor: '#7C5CFF' }}
    }});
    let zoom = 1;
    const el = document.getElementById('diagram');
    function apply() {{ el.style.transform = 'scale(' + zoom + ')'; }}
    function zoomIn() {{ zoom = Math.min(zoom + 0.15, 3); apply(); }}
    function zoomOut() {{ zoom = Math.max(zoom - 0.15, 0.4); apply(); }}
    function resetZoom() {{ zoom = 1; apply(); }}
  </script>
</body>
</html>
"""


def render_standalone_html(
    mermaid_source: str,
    title: str = "Lineage diagram",
    stats_text: str = "",
) -> str:
    """Render a self-contained HTML page that displays the Mermaid diagram with zoom controls."""
    return _STANDALONE_HTML_TEMPLATE.format(
        title=escape(title),
        stats=escape(stats_text),
        mermaid_source=escape(mermaid_source),
    )


def sample_lineage_diagram() -> str:
    nodes = [
        LineageNode(id="src_cust_mstr", label="SRC: cust_mstr", node_type="source"),
        LineageNode(id="src_ord_hdr_dtl", label="SRC: ord_hdr_dtl", node_type="source"),
        LineageNode(id="src_lineitm_fct", label="SRC: lineitm_fct", node_type="source"),
        LineageNode(id="cte_customer_orders", label="CTE: customer_orders"),
        LineageNode(id="cte_support_data", label="CTE: support_data", greyed=True),
        LineageNode(id="final_result", label="FINAL: result"),
    ]

    edges = [
        LineageEdge(source="src_cust_mstr", target="cte_customer_orders"),
        LineageEdge(source="src_ord_hdr_dtl", target="cte_customer_orders"),
        LineageEdge(source="src_lineitm_fct", target="cte_customer_orders"),
        LineageEdge(source="cte_customer_orders", target="final_result"),
        LineageEdge(source="cte_support_data", target="final_result", dashed=True),
    ]

    return render_topdown_mermaid(nodes, edges, graph_title="Sample lineage diagram")
