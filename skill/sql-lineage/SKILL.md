---
name: sql-lineage
description: Generate a lineage flowchart and README report from a SQL file. Use when the user asks to "lineage", "visualize", "diagram", "flowchart", or "trace data flow in" a SQL query, or wants to understand which source tables feed which CTEs. Accepts a path to a .sql file. If the user pastes SQL inline, write it to a temp .sql file first.
---

# sql-lineage

This skill calls the **Charu-ai SQL Lineage Studio** CLI to produce, on disk, three artifacts that explain a SQL query:

- `diagram.html` — a self-contained interactive flowchart the user opens in their browser (zoom, pan, no server needed)
- `diagram.mmd` — raw Mermaid source for embedding elsewhere
- `README.md` — source tables, intermediate CTEs, and extracted business rules

## How to invoke

From the Charu-ai repo root:

```bash
python3 -m src.cli "$SQL_PATH"
```

- `$SQL_PATH` is the path to the SQL file the user gave you.
- If the user pasted SQL inline instead, write it to `/tmp/<short-name>.sql` and pass that path.
- Pass `--output-dir <abs-path>` if the user wants the report somewhere specific (default is `./lineage/`).

The CLI prints exactly one line to stdout — a summary like:

> `Wrote lineage/foo — 8 sources, 12 CTEs, layout TD — files: README.md / diagram.mmd / diagram.html`

## What to tell the user — and what NOT to do

**DO** relay the CLI's summary line and tell the user:

- Open `<report-dir>/diagram.html` in their browser for the interactive flowchart
- Open `<report-dir>/README.md` in their editor for the text explanation
- The `.mmd` file is there if they want to paste the diagram into another Mermaid tool

**DO NOT:**

- Read `README.md` or `diagram.mmd` into your context to quote back to the user. These can be large for real queries. The user has the files; they'll open them. Quoting wastes their tokens.
- Render the Mermaid block inline in your reply.
- Re-summarize the README. The README already is the summary.

The only time to read the generated files is if the user explicitly asks ("what's in the README?", "show me the source tables"). Then read selectively, not the whole file.

## Prerequisites

If `python3 -m src.cli` fails with `ModuleNotFoundError: No module named 'src'`, tell the user:

> "This skill needs the Charu-ai repo installed. Clone it from the GitHub URL in your skill install instructions, run `pip install -r requirements.txt` from the repo root, then try again."

## Limitations to mention if relevant

- Table/CTE-level lineage only — column-level lineage is on the roadmap (`sqlglot.lineage` is the planned path).
- The parser uses `sqlglot` (AST-based), so most dialects (Snowflake, BigQuery, Postgres, Redshift, Teradata, etc.) parse cleanly. If a particular dialect-specific construct fails, you can pass `dialect="snowflake"` (or similar) to `extract_lineage_from_sql` — but the CLI doesn't currently expose that flag.
- `WHERE` predicates only surface as source-node filter badges when the column is aliased OR the predicate's CTE has exactly one source table. Otherwise, attribution is ambiguous without schema info.
- This skill diagrams existing SQL; it does not translate between dialects.

## Optional follow-up

For an interactive editor + history of past reports, the user can run:

```bash
python3 -m src.webapp
```

from the repo root and visit <http://127.0.0.1:8000>.
