"""SQL lineage extraction via sqlglot AST.

Public surface (stable for tests and the webapp):
- `extract_lineage_from_sql(sql, dialect=None) -> (nodes, edges)`
- `extract_business_rules(sql, dialect=None) -> List[str]`
- `render_lineage_report(sql_path, output_dir, graph_type='LR', dialect=None) -> LineageReport`
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import sqlglot
from sqlglot import exp

from src.diagram import (
    LineageEdge,
    LineageNode,
    render_standalone_html,
    render_topdown_mermaid,
)


@dataclass
class LineageReport:
    report_dir: Path
    readme_path: Path
    diagram_mmd_path: Path
    diagram_html_path: Path
    sources: int
    ctes: int
    layout: str

    @property
    def summary_line(self) -> str:
        return (
            f"Wrote {self.report_dir} — {self.sources} source"
            f"{'s' if self.sources != 1 else ''}, "
            f"{self.ctes} CTE{'s' if self.ctes != 1 else ''}, "
            f"layout {self.layout} — files: README.md / diagram.mmd / diagram.html"
        )

    @property
    def open_html_command(self) -> str:
        return f"open {self.diagram_html_path}"

    @property
    def open_readme_command(self) -> str:
        return f"open {self.readme_path}"


# -----------------------------------------------------------------------------
# AST helpers


def _parse(sql: str, dialect: Optional[str] = None) -> List[exp.Expression]:
    """Parse SQL into a list of top-level statements. Skips empty/null parses."""
    try:
        statements = sqlglot.parse(sql, read=dialect)
    except sqlglot.errors.ParseError:
        # Fall back to permissive single-statement parse — better to ship a
        # partial diagram than fail loudly on dialect-specific quirks.
        statements = [sqlglot.parse_one(sql, read=dialect, error_level=None)]
    return [s for s in statements if s is not None]


def _qualified_name(table: exp.Table) -> str:
    """Render a (catalog.)(schema.)table name as a dot-joined string."""
    parts = [p for p in (table.catalog, table.db, table.name) if p]
    return ".".join(parts) if parts else table.name


def _destination_of(stmt: exp.Expression) -> Optional[Tuple[str, str, exp.Expression]]:
    """If the statement writes to a named destination, return (name, kind, inner_select)."""
    if isinstance(stmt, exp.Insert):
        target = stmt.this
        if isinstance(target, exp.Schema):
            target = target.this
        if isinstance(target, exp.Table):
            return _qualified_name(target), "target", stmt.expression
    elif isinstance(stmt, exp.Create):
        kind_str = (stmt.args.get("kind") or "").upper()
        is_temp = False
        properties = stmt.args.get("properties")
        if properties is not None:
            for prop in properties.expressions:
                if isinstance(prop, exp.TemporaryProperty):
                    is_temp = True
                    break
        target = stmt.this
        if isinstance(target, exp.Schema):
            target = target.this
        if not isinstance(target, exp.Table):
            return None
        name = _qualified_name(target)
        inner = stmt.expression
        if is_temp:
            return name, "temp", inner
        if kind_str == "VIEW":
            return name, "view", inner
        if kind_str == "TABLE":
            return name, "target", inner
    return None


def _select_body(stmt: exp.Expression) -> exp.Expression:
    """Return the SELECT body of a statement (the part that contains FROM/JOIN/CTEs)."""
    dest = _destination_of(stmt)
    if dest is not None and dest[2] is not None:
        return dest[2]
    return stmt


def _tables_in_scope(node: exp.Expression, skip_ctes: bool = True) -> List[exp.Table]:
    """Return tables referenced directly in this node's scope, optionally skipping
    tables that live inside a CTE's body (so we don't double-count them at the
    outer-SELECT level)."""
    out: List[exp.Table] = []
    for table in node.find_all(exp.Table):
        if skip_ctes and table.find_ancestor(exp.CTE) is not None:
            continue
        out.append(table)
    return out


def _join_conditions_for(
    scope: exp.Expression,
    target_table_name: str,
    inside_cte: Optional[exp.CTE] = None,
) -> List[str]:
    """For each JOIN whose joined table matches `target_table_name`, return a short
    rendering of the ON predicate or USING clause. Used for edge labels.

    `inside_cte` scopes the search: when None, skip joins that live inside any
    CTE body (we're processing the outermost SELECT). When set to a specific
    CTE, only include joins whose nearest CTE ancestor IS that CTE.
    """
    out: List[str] = []
    for join in scope.find_all(exp.Join):
        ancestor = join.find_ancestor(exp.CTE)
        if inside_cte is None and ancestor is not None:
            continue
        if inside_cte is not None and ancestor is not inside_cte:
            continue
        this = join.this
        if not isinstance(this, exp.Table):
            continue
        if _qualified_name(this) != target_table_name:
            continue
        on = join.args.get("on")
        using = join.args.get("using")
        if on is not None:
            out.append(_render_predicate(on))
        elif using:
            cols = ", ".join(u.sql() for u in using)
            out.append(f"USING ({cols})")
    return out


def _render_predicate(expr: exp.Expression, max_len: int = 60) -> str:
    """Render a SQL predicate as a compact one-liner, truncating if necessary."""
    text = " ".join(expr.sql().split())
    if len(text) > max_len:
        text = text[: max_len - 1] + "…"
    return text


def _where_predicates_touching(
    scope: exp.Expression,
    table_alias_to_name: Dict[str, str],
    inside_cte: Optional[exp.CTE] = None,
) -> Dict[str, List[str]]:
    """Walk WHERE clauses in `scope` and attribute single-table equality
    predicates to source tables by alias.

    `inside_cte` follows the same convention as `_join_conditions_for` to scope
    the walk to either the outer SELECT or a specific CTE body.

    Returns: {table_qualified_name: [predicate_strings...]}.
    """
    out: Dict[str, List[str]] = {}
    # If scope has exactly one source table, unqualified columns belong to it
    sole_table: Optional[str] = None
    if len(set(table_alias_to_name.values())) == 1:
        sole_table = next(iter(table_alias_to_name.values()))

    for where in scope.find_all(exp.Where):
        ancestor = where.find_ancestor(exp.CTE)
        if inside_cte is None and ancestor is not None:
            continue
        if inside_cte is not None and ancestor is not inside_cte:
            continue
        predicate = where.this
        if predicate is None:
            continue
        for atom in _split_and(predicate):
            cols = list(atom.find_all(exp.Column))
            if not cols:
                continue
            referenced_tables: Set[str] = set()
            has_unqualified = False
            for col in cols:
                alias = col.table
                if alias and alias in table_alias_to_name:
                    referenced_tables.add(table_alias_to_name[alias])
                elif not alias:
                    has_unqualified = True
            # Unqualified-only predicates attribute to the sole source if unambiguous
            if not referenced_tables and has_unqualified and sole_table is not None:
                referenced_tables.add(sole_table)
            # Only attribute single-table predicates (filters, not join conditions)
            if len(referenced_tables) == 1:
                tname = next(iter(referenced_tables))
                out.setdefault(tname, []).append(_render_predicate(atom))
    return out


def _split_and(expr: exp.Expression) -> List[exp.Expression]:
    """Flatten an AND tree into its leaf predicates."""
    if isinstance(expr, exp.And):
        return _split_and(expr.this) + _split_and(expr.expression)
    return [expr]


# -----------------------------------------------------------------------------
# Lineage extraction


def extract_lineage_from_sql(
    sql: str, dialect: Optional[str] = None
) -> Tuple[List[LineageNode], List[LineageEdge]]:
    """Build a list of unique LineageNodes and LineageEdges from a SQL script.

    Supports multi-statement scripts. Each statement's destination becomes a node;
    later statements that read from a prior destination get linked through.
    """
    statements = _parse(sql, dialect)

    nodes: Dict[str, LineageNode] = {}
    edges: List[LineageEdge] = []
    edge_keys: Set[Tuple[str, str, bool, str]] = set()
    cte_downstream: Dict[str, int] = {}
    prior_destinations: Dict[str, str] = {}  # qualified_name -> node_id
    source_filters: Dict[str, List[str]] = {}  # source qualified_name -> list of predicates

    def node_id_for(name: str, kind: str) -> str:
        slug = name.replace(".", "_")
        if kind == "source":
            return f"src_{slug}"
        if kind == "cte":
            return f"cte_{slug}"
        if kind == "final":
            return "final_result"
        return f"dest_{slug}"

    def label_for(name: str, kind: str) -> str:
        if kind == "final":
            return "FINAL: result"
        prefix = {
            "source": "SRC",
            "cte": "CTE",
            "target": "TARGET",
            "view": "VIEW",
            "temp": "TEMP",
        }[kind]
        return f"{prefix}: {name}"

    def upsert_node(name: str, kind: str) -> str:
        nid = node_id_for(name, kind)
        if nid not in nodes:
            node_type = "target" if kind == "final" else kind
            nodes[nid] = LineageNode(
                id=nid, label=label_for(name, kind), node_type=node_type
            )
        return nid

    def upsert_edge(src_id: str, tgt_id: str, label: str = "", dashed: bool = False) -> None:
        key = (src_id, tgt_id, dashed, label)
        if key in edge_keys:
            return
        edge_keys.add(key)
        edges.append(LineageEdge(source=src_id, target=tgt_id, dashed=dashed, label=label))

    def resolve_source(name: str, kind_hint: str = "source") -> str:
        """Return the node id for a referenced table — prefer prior destinations
        (so multi-statement scripts chain through), else treat as a fresh source."""
        if name in prior_destinations:
            return prior_destinations[name]
        return upsert_node(name, kind_hint)

    def process_cte(cte: exp.CTE, cte_name_set: Set[str]) -> None:
        cte_name = cte.alias
        cte_id = upsert_node(cte_name, "cte")
        inner = cte.this  # the SELECT inside

        # Build alias-to-qualified-name map for WHERE attribution
        alias_map: Dict[str, str] = {}
        for tbl in inner.find_all(exp.Table):
            if tbl.find_ancestor(exp.CTE) is not cte:
                continue
            alias = tbl.alias_or_name
            qname = _qualified_name(tbl)
            if qname not in cte_name_set:
                alias_map[alias] = qname

        # Attribute WHERE predicates from inside this CTE to source nodes
        filters = _where_predicates_touching(inner, alias_map, inside_cte=cte)
        for src_name, preds in filters.items():
            source_filters.setdefault(src_name, []).extend(preds)

        for tbl in inner.find_all(exp.Table):
            if tbl.find_ancestor(exp.CTE) is not cte:
                # Skip tables nested in OTHER CTE definitions (handled elsewhere)
                continue
            qname = _qualified_name(tbl)
            if qname in cte_name_set:
                # CTE-to-CTE reference
                upstream_cte_id = upsert_node(qname, "cte")
                upsert_edge(upstream_cte_id, cte_id)
                cte_downstream[qname] = cte_downstream.get(qname, 0) + 1
            else:
                src_id = resolve_source(qname)
                join_conds = _join_conditions_for(inner, qname, inside_cte=cte)
                label = join_conds[0] if join_conds else ""
                upsert_edge(src_id, cte_id, label=label)

    def process_top_scope(stmt_body: exp.Expression, cte_name_set: Set[str], dest_id: str) -> None:
        # Walk only the outer-most SELECT, excluding CTE bodies
        alias_map: Dict[str, str] = {}
        for tbl in stmt_body.find_all(exp.Table):
            if tbl.find_ancestor(exp.CTE) is not None:
                continue
            alias = tbl.alias_or_name
            qname = _qualified_name(tbl)
            if qname not in cte_name_set:
                alias_map[alias] = qname

        filters = _where_predicates_touching(stmt_body, alias_map)
        for src_name, preds in filters.items():
            source_filters.setdefault(src_name, []).extend(preds)

        for tbl in stmt_body.find_all(exp.Table):
            if tbl.find_ancestor(exp.CTE) is not None:
                continue
            qname = _qualified_name(tbl)
            if qname in cte_name_set:
                upstream_cte_id = upsert_node(qname, "cte")
                upsert_edge(upstream_cte_id, dest_id)
                cte_downstream[qname] = cte_downstream.get(qname, 0) + 1
            else:
                src_id = resolve_source(qname)
                join_conds = _join_conditions_for(stmt_body, qname)
                label = join_conds[0] if join_conds else ""
                upsert_edge(src_id, dest_id, label=label)

    for stmt in statements:
        dest = _destination_of(stmt)
        if dest is not None:
            dest_name, dest_kind, _ = dest
            dest_id = upsert_node(dest_name, dest_kind)
            prior_destinations[dest_name] = dest_id
        else:
            dest_id = upsert_node("result", "final")

        body = _select_body(stmt)
        if body is None:
            continue

        ctes = list(body.find_all(exp.CTE))
        cte_name_set = {c.alias for c in ctes}

        for cte in ctes:
            process_cte(cte, cte_name_set)

        process_top_scope(body, cte_name_set, dest_id)

    # De-emphasize CTEs that feed at most one downstream consumer (small fan-out
    # CTEs could be inlined). This now correctly counts DOWNSTREAM uses, not
    # upstream sources.
    for cte_qname, downstream_count in list(cte_downstream.items()):
        cte_id = node_id_for(cte_qname, "cte")
        if cte_id not in nodes:
            continue
        if downstream_count <= 1:
            old = nodes[cte_id]
            nodes[cte_id] = LineageNode(
                id=old.id, label=old.label, greyed=True, node_type="cte"
            )
    # Also grey CTEs never referenced downstream (orphans / dead code).
    for nid, node in list(nodes.items()):
        if node.node_type == "cte" and not node.greyed:
            cte_qname = nid[4:].replace("_", ".") if "_" in nid[4:] else nid[4:]
            if cte_qname not in cte_downstream:
                # Try the raw stripped name (no dot conversion)
                bare = nid[len("cte_"):]
                if bare not in cte_downstream:
                    nodes[nid] = LineageNode(
                        id=node.id, label=node.label, greyed=True, node_type="cte"
                    )

    # Append filter badges to source node labels (second-line annotation)
    for nid, node in list(nodes.items()):
        if node.node_type != "source":
            continue
        # Map node id back to qualified name to look up filters
        bare = nid[len("src_"):]
        # The qualified name uses dots; the node id uses underscores. Try both.
        qname_candidates = {bare, bare.replace("_", ".")}
        preds: List[str] = []
        for cand in qname_candidates:
            if cand in source_filters:
                preds = source_filters[cand]
                break
        if preds:
            # Deduplicate and cap at 2 predicates per node to avoid bloat
            seen: Set[str] = set()
            uniq: List[str] = []
            for p in preds:
                if p not in seen:
                    seen.add(p)
                    uniq.append(p)
                if len(uniq) >= 2:
                    break
            badge = "<br/>" + "<br/>".join(f"[{p}]" for p in uniq)
            nodes[nid] = LineageNode(
                id=node.id,
                label=node.label + badge,
                node_type=node.node_type,
                greyed=node.greyed,
            )

    return list(nodes.values()), edges


# -----------------------------------------------------------------------------
# Business-rules narrative


def _join_summary(scope: exp.Expression) -> str:
    join_kinds: List[str] = []
    for join in scope.find_all(exp.Join):
        if join.find_ancestor(exp.CTE) is not None and join is not scope.find(exp.Join):
            # Only count joins at this scope level
            continue
        kind = (join.args.get("kind") or "").upper().strip()
        side = (join.args.get("side") or "").upper().strip()
        # LEFT/RIGHT/FULL imply OUTER — don't add a default INNER tag to them.
        if side and kind:
            label = f"{side} {kind} JOIN"
        elif side:
            label = f"{side} JOIN"
        elif kind:
            label = f"{kind} JOIN"
        else:
            label = "INNER JOIN"
        if label not in join_kinds:
            join_kinds.append(label)
    if not join_kinds:
        return "reads from source tables"
    return f"joins tables using {', '.join(join_kinds)}"


def _select_summary(scope: exp.Expression, max_len: int = 120) -> str:
    selects = list(scope.find_all(exp.Select))
    if not selects:
        return "selected columns"
    cols = selects[0].expressions
    text = ", ".join(c.sql() for c in cols)
    text = " ".join(text.split())
    if len(text) > max_len:
        text = text[: max_len - 3] + "..."
    return text


def _has_aggregate(scope: exp.Expression) -> bool:
    if scope.find(exp.Group) is not None:
        return True
    for agg in scope.find_all(exp.AggFunc):
        if agg.find_ancestor(exp.CTE) is not None and agg.find_ancestor(exp.CTE) is not scope.find_ancestor(exp.CTE):
            continue
        return True
    return False


def _describe_cte_ast(cte: exp.CTE, cte_name_set: Set[str]) -> str:
    body = cte.this
    refs: List[str] = []
    seen: Set[str] = set()
    for tbl in body.find_all(exp.Table):
        if tbl.find_ancestor(exp.CTE) is not cte:
            continue
        qname = _qualified_name(tbl)
        if qname in seen:
            continue
        seen.add(qname)
        prefix = "CTE" if qname in cte_name_set else "SRC"
        refs.append(f"{prefix}: {qname}")
    table_list = ", ".join(refs) if refs else "source tables"
    select_summary = _select_summary(body)
    join_summary = _join_summary(body)
    aggregate = " It also performs aggregation." if _has_aggregate(body) else ""
    return f"CTE `{cte.alias}` {join_summary} from {table_list}. It selects {select_summary}.{aggregate}"


_DESTINATION_VERBS = {
    "target": "writes to",
    "view":   "defines view",
    "temp":   "materializes temp table",
}


def _describe_final_ast(
    body: exp.Expression,
    cte_name_set: Set[str],
    destination: Optional[Tuple[str, str]],
    prior_destinations: Set[str],
) -> str:
    refs: List[str] = []
    seen: Set[str] = set()
    for tbl in body.find_all(exp.Table):
        if tbl.find_ancestor(exp.CTE) is not None:
            continue
        qname = _qualified_name(tbl)
        # Skip the destination table itself (it appears as Insert.this / Create.this)
        if destination and qname == destination[0]:
            continue
        if qname in seen:
            continue
        seen.add(qname)
        if qname in cte_name_set:
            refs.append(f"CTE: {qname}")
        elif qname in prior_destinations:
            refs.append(f"TARGET: {qname}")
        else:
            refs.append(f"SRC: {qname}")
    source_list = ", ".join(refs) if refs else "intermediate results"
    select_summary = _select_summary(body)
    join_summary = _join_summary(body)
    if destination:
        dest_name, dest_kind = destination
        verb = _DESTINATION_VERBS.get(dest_kind, "writes to")
        return (
            f"Final query {verb} `{dest_name}` by reading from {source_list} "
            f"({join_summary}). It selects {select_summary}."
        )
    return f"Final query {join_summary} from {source_list}. It selects {select_summary}."


def extract_business_rules(sql: str, dialect: Optional[str] = None) -> List[str]:
    statements = _parse(sql, dialect)
    rules: List[str] = []
    prior_dests: Set[str] = set()
    for stmt in statements:
        body = _select_body(stmt)
        if body is None:
            continue
        ctes = list(body.find_all(exp.CTE))
        cte_name_set = {c.alias for c in ctes}
        for cte in ctes:
            rules.append(_describe_cte_ast(cte, cte_name_set))
        dest = _destination_of(stmt)
        dest_tuple = (dest[0], dest[1]) if dest else None
        rules.append(_describe_final_ast(body, cte_name_set, dest_tuple, prior_dests))
        if dest:
            prior_dests.add(dest[0])
    return rules


# -----------------------------------------------------------------------------
# Report rendering


_LEGEND_LINES = [
    "## Legend",
    "Each node in the diagram is shaped and colored by its role in the data flow:",
    "",
    "| Type | Shape | What it means |",
    "|---|---|---|",
    "| **Source** | cylinder `[( )]` (blue) | Existing table read by the query. May show `[filter]` annotations underneath when a WHERE predicate isolates it. |",
    "| **CTE (intermediate)** | rounded `( )` (slate) | `WITH … AS (…)` block, lives only for this query. |",
    "| **Target table** | double-bordered `[[ ]]` (green) | Written via `INSERT INTO` or `CREATE TABLE AS`. |",
    "| **View** | parallelogram `[/ /]` (cyan) | Defined via `CREATE [OR REPLACE] VIEW`. |",
    "| **Temp table** | hexagon `{{ }}` (amber) | Defined via `CREATE TEMP TABLE`. |",
    "",
    "Edge labels show JOIN conditions when present. A node is **de-emphasized** (grey) when its CTE feeds at most one downstream consumer — it could often be inlined.",
]


def render_lineage_report(
    sql_path: Path,
    output_dir: Path,
    graph_type: str = "LR",
    dialect: Optional[str] = None,
) -> LineageReport:
    sql = sql_path.read_text()
    nodes, edges = extract_lineage_from_sql(sql, dialect)
    business_rules = extract_business_rules(sql, dialect)

    source_nodes = [node.label for node in nodes if node.node_type == "source"]
    cte_nodes = [node for node in nodes if node.node_type == "cte"]
    target_nodes = [node for node in nodes if node.node_type == "target" and node.id != "final_result"]
    view_nodes = [node for node in nodes if node.node_type == "view"]
    temp_nodes = [node for node in nodes if node.node_type == "temp"]

    report_dir = output_dir / sql_path.stem
    report_dir.mkdir(parents=True, exist_ok=True)
    target_path = report_dir / "README.md"
    diagram_path = report_dir / "diagram.mmd"
    html_path = report_dir / "diagram.html"

    mermaid_source = render_topdown_mermaid(
        nodes, edges, graph_title=sql_path.name, graph_type=graph_type
    )
    diagram_path.write_text(mermaid_source)

    stats_text = (
        f"{len(source_nodes)} source table"
        f"{'s' if len(source_nodes) != 1 else ''} · "
        f"{len(cte_nodes)} CTE{'s' if len(cte_nodes) != 1 else ''} · "
        f"{graph_type.upper()} layout"
    )
    html_source = render_standalone_html(
        mermaid_source, title=sql_path.name, stats_text=stats_text
    )
    html_path.write_text(html_source)

    lines: List[str] = [
        f"# {sql_path.stem} lineage report",
        "",
        f"**Source SQL:** `{sql_path.name}`",
        "",
        "## Overview",
        "This document explains the data flow, node types, and business rules for the SQL query.",
        "",
        "## Source tables",
    ]
    # Strip the inline <br/> filter badges from the README list — readability first
    for source in sorted(source_nodes):
        clean = source.split("<br/>")[0]
        lines.append(f"- {clean}")

    lines.extend(["", "## Intermediate CTEs"])
    for node in cte_nodes:
        grey_text = " (de-emphasized)" if node.greyed else ""
        lines.append(f"- {node.label}{grey_text}")

    if target_nodes or view_nodes or temp_nodes:
        lines.extend(["", "## Destinations"])
        for node in target_nodes + view_nodes + temp_nodes:
            lines.append(f"- {node.label}")

    lines.extend(["", "## Business rules"])
    for rule in business_rules:
        lines.append(f"- {rule}")

    lines.append("")
    lines.extend(_LEGEND_LINES)

    lines.extend([
        "",
        "## Lineage diagram",
        "The Mermaid source for this diagram is saved in `diagram.mmd`.",
        "Copy the contents into https://mermaid.live to preview and export the lineage graph.",
        "",
        "```mermaid",
        mermaid_source,
        "```",
    ])

    target_path.write_text("\n".join(lines) + "\n")
    return LineageReport(
        report_dir=report_dir,
        readme_path=target_path,
        diagram_mmd_path=diagram_path,
        diagram_html_path=html_path,
        sources=len(source_nodes),
        ctes=len(cte_nodes),
        layout=graph_type.upper(),
    )
