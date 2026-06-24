# charu-ai · Lineage Studio

Parse any SQL file → get a Mermaid lineage diagram and a structured business-rules report.

Available as a **CLI**, a **local web app**, or a **Claude Code skill**. Built on `sqlglot` so it works across dialects (Snowflake, BigQuery, Postgres, Redshift, etc.) — no shop-specific assumptions.

```mermaid
%%{init: {'flowchart': {'curve': 'linear'}}}%%
graph LR
  subgraph sg_source ["Sources"]
    direction LR
    src_cust_mstr[("SRC: cust_mstr")]
    src_ord_hdr_dtl[("SRC: ord_hdr_dtl")]
    src_lineitm_fct[("SRC: lineitm_fct")]
  end
  subgraph sg_cte ["Intermediate (CTEs)"]
    direction LR
    cte_customer_orders("CTE: customer_orders")
    cte_support_data("CTE: support_data")
  end
  subgraph sg_target ["Target tables"]
    direction LR
    final_result[["FINAL: result"]]
  end
  src_cust_mstr --> cte_customer_orders
  src_ord_hdr_dtl -->|"c.c_cust_id = o.o_cust_key"| cte_customer_orders
  src_lineitm_fct -->|"o.o_ord_key = l.l_ord_key"| cte_customer_orders
  src_lineitm_fct --> cte_support_data
  cte_customer_orders --> final_result
  cte_support_data --> final_result
  classDef source fill:#1E3A8A,stroke:#3B82F6,color:#DBEAFE;
  class src_cust_mstr,src_ord_hdr_dtl,src_lineitm_fct source;
  classDef target fill:#065F46,stroke:#3DDC97,color:#D1FAE5;
  class final_result target;
  classDef greyed fill:#1F2024,stroke:#3A3D44,color:#5A5D64;
  class cte_customer_orders,cte_support_data greyed;
  classDef section fill:#16181D,stroke:#2A2D33,color:#8A8C93;
  class sg_source,sg_cte,sg_target section;
```

---

## What you get

For every SQL input, the tool emits three artifacts under `lineage/<query-name>/`:

| File | Purpose |
|---|---|
| `README.md` | Source tables, intermediate CTEs, destinations, extracted business rules, embedded Mermaid block |
| `diagram.mmd` | Raw Mermaid source — paste into [mermaid.live](https://mermaid.live) or any Mermaid renderer |
| `diagram.html` | Self-contained interactive flowchart (zoom controls, no server needed) |

The diagram groups nodes into labeled sections by role and color-codes them:

| Node type | Shape | Detected from |
|---|---|---|
| **Source** | cylinder `[( )]` (blue) | Any table read by the query — may carry `[filter]` annotations from matching `WHERE` predicates |
| **CTE (intermediate)** | rounded `( )` (slate) | `WITH name AS (…)` |
| **Target table** | double-bordered `[[ ]]` (green) | `INSERT INTO`, `CREATE TABLE … AS` |
| **View** | parallelogram `[/ /]` (cyan) | `CREATE [OR REPLACE] VIEW` |
| **Temp table** | hexagon `{{ }}` (amber) | `CREATE TEMP TABLE` |

Edges carry JOIN conditions when the parser can extract them. CTEs feeding only one downstream consumer are de-emphasized (greyed) so the main flow stands out.

---

## Quick start

### CLI

```bash
git clone https://github.com/<your-handle>/charu-ai.git
cd charu-ai
pip install -r requirements.txt
python3 -m src.cli samples/q15_top_supplier.sql
```

Output:

```
Wrote lineage/q15_top_supplier — 2 sources, 1 CTE, layout LR — files: README.md / diagram.mmd / diagram.html
```

Open the HTML in your browser, or paste the `.mmd` into [mermaid.live](https://mermaid.live).

### Web app

```bash
python3 -m src.webapp
```

Then visit <http://127.0.0.1:8000>. The editor is pre-filled with a sample query — click **Generate** to see your first lineage diagram. Past reports are listed in the left rail with shareable permalinks at `/reports/<name>`.

### As a Claude Code skill

```bash
mkdir -p ~/.claude/skills
ln -s "$(pwd)/skill/sql-lineage" ~/.claude/skills/sql-lineage
```

Restart Claude Code and ask: *"Use the sql-lineage skill on samples/q15_top_supplier.sql"*. Full details in [skill/sql-lineage/README.md](skill/sql-lineage/README.md).

---

## Example outputs

Every TPC-H benchmark query (Q1 through Q22) ships as a bundled sample. See:

- [lineage/q05_local_supplier_volume/](lineage/q05_local_supplier_volume/) — 6-way comma-FROM join
- [lineage/q15_top_supplier/](lineage/q15_top_supplier/) — CTE + multi-table final
- [lineage/q22_global_sales_opportunity/](lineage/q22_global_sales_opportunity/) — correlated subqueries

Each folder has the README + Mermaid + HTML for that query.

---

## What the parser handles

The extractor walks the `sqlglot` AST, so it correctly handles:

- **Schema-qualified names** — `myschema.mytable`, `db.schema.table` (no truncation)
- **Multi-statement scripts** — `CREATE TABLE … AS; CREATE VIEW … AS; INSERT INTO …` all get distinct destination nodes; sources of statement N pick up destinations from statements 1..N–1
- **All major SQL constructs** — explicit `JOIN … ON`, comma-FROM lists, `USING (cols)`, `UNION ALL` / `INTERSECT` / `EXCEPT`, correlated subqueries, derived tables, window functions, `QUALIFY`
- **Function-FROM separators** — `EXTRACT(year FROM col)`, `TRIM(… FROM …)`, `SUBSTRING(c FROM 1 FOR 2)` won't trip the table extractor
- **Edge deduplication** — repeated table references in a single FROM-list produce one edge, not several stacked arrows

### Current limitations

- **Table-level only** — column-level lineage is not emitted (planned; `sqlglot.lineage` is the path)
- **Filter attribution** — `WHERE` predicates surface as source-node badges only when the column is aliased OR the predicate's CTE has exactly one source table (otherwise sqlglot can't unambiguously attribute an unqualified column without schema info)

---

## Project layout

```
src/
  cli.py             argparse entrypoint — `python -m src.cli path/to/query.sql`
  webapp.py          Flask app (routes: /, /reports/<name>, /api/reports, /download/...)
  lineage.py         sqlglot AST walker — extracts sources, CTEs, destinations, JOIN conds, filters
  diagram.py         Mermaid renderer — subgraph sections by type, classDefs, straight edges
  samples.py         Bundled sample SQL inlined as a Python constant (webapp pre-fill)
  templates/         base.html + index.html
  static/app.css     Linear-inspired dark theme
samples/             22 TPC-H benchmark queries (Q1–Q22) — the canonical example inputs
lineage/             Generated reports per query (committed for the bundled samples)
tests/               pytest — engine + Mermaid renderer + route-level Flask test_client
skill/sql-lineage/   Claude Code skill packaging
```

Generated reports for user-supplied SQL (anything outside the bundled `samples/`) are gitignored — only the canonical 22 examples ship in the repo.

---

## Run the tests

```bash
python3 -m pytest -q
```

18 tests across three files: `test_lineage.py` (AST extraction), `test_diagram.py` (Mermaid rendering), `test_webapp.py` (route-level via Flask `test_client`).

---

## Roadmap

- **Column-level lineage** — `sqlglot.lineage` module exists; just need to wire it through the node model and renderer
- **Layered CTE subgraphs** — split "raw" (touches sources) from "derived" (only touches other CTEs) into nested sections for large pipelines
- **ELK renderer** for very dense diagrams (>20 edges)
- **`click` tooltips** showing full SELECT column list + WHERE predicate per node
- **Translator** — `sqlglot`-based AST rewriter that renames tables/columns via a YAML mapping, so a legacy-schema query can be auto-translated to a target-schema equivalent
- **DuckDB round-trip tests** — load TPC-H, run both translated/original, assert equivalence

---

## Tech notes

- Python 3.10+, Flask, vanilla JS (no build step)
- `sqlglot` 30+ for SQL parsing — dialect-aware AST
- Mermaid 10 via CDN with `'curve': 'linear'` for straight edges
- Brand tokens defined as CSS custom properties in `src/static/app.css`
