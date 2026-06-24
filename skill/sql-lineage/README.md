# sql-lineage skill (for Claude Code)

A Claude Code skill that wraps the **charu-ai SQL Lineage Studio** so you can ask Claude to diagram any SQL file from the terminal or your editor.

For every SQL input the skill produces three artifacts:

- `diagram.html` — self-contained interactive flowchart you open in a browser
- `diagram.mmd` — raw Mermaid source (for embedding in docs, pasting into mermaid.live, etc.)
- `README.md` — source tables, intermediate CTEs, destinations, and extracted business rules

## Install

1. Clone charu-ai and install dependencies:

    ```bash
    git clone https://github.com/<your-handle>/charu-ai.git
    cd charu-ai
    pip install -r requirements.txt
    ```

2. Symlink the skill into your Claude Code skills directory:

    ```bash
    mkdir -p ~/.claude/skills
    ln -s "$(pwd)/skill/sql-lineage" ~/.claude/skills/sql-lineage
    ```

    (Or `cp -R` if you'd rather copy than symlink.)

3. Restart Claude Code so it picks up the new skill.

## Use

From inside the charu-ai repo, ask Claude any of:

- "Use the sql-lineage skill on samples/q15_top_supplier.sql"
- "Diagram the lineage of this SQL: <paste>"
- "Show me which tables feed which CTEs in my_query.sql"

Claude will run the underlying CLI, then point you at the generated `diagram.html` and `README.md`.

## What the diagrams look like

Nodes are grouped into labeled sections by their role — Sources → CTEs → Targets — with distinct shapes and colors per type. Edges carry JOIN conditions when the parser can extract them; source nodes carry `[filter]` badges for relevant `WHERE` predicates. See [the bundled samples](../../lineage/) for 22 worked TPC-H examples.

## Uninstall

```bash
rm ~/.claude/skills/sql-lineage
```
