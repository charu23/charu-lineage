from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import markdown as md
from flask import (
    Flask,
    abort,
    jsonify,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from src.lineage import render_lineage_report
from src.samples import SAMPLE_NAME, SAMPLE_SQL

app = Flask(__name__, template_folder="templates", static_folder="static")
BASE_DIR = Path(__file__).resolve().parent.parent
LINEAGE_DIR = BASE_DIR / "lineage"
LINEAGE_DIR.mkdir(exist_ok=True)
SAMPLE_REPORT_LABEL = "TPC-H Q01 (pricing summary)"


def _read_sample_sql() -> str:
    return SAMPLE_SQL


def _relative_time(dt: datetime) -> str:
    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = now - dt
    seconds = int(delta.total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    if days < 7:
        return f"{days}d ago"
    weeks = days // 7
    if weeks < 5:
        return f"{weeks}w ago"
    months = days // 30
    if months < 12:
        return f"{months}mo ago"
    years = days // 365
    return f"{years}y ago"


def list_reports() -> List[dict]:
    """Return reports under lineage/ sorted by mtime desc."""
    if not LINEAGE_DIR.exists():
        return []
    reports = []
    for path in LINEAGE_DIR.iterdir():
        if not path.is_dir():
            continue
        if path.name.startswith("."):
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        reports.append({
            "name": path.name,
            "mtime": mtime,
            "relative_time": _relative_time(
                datetime.fromtimestamp(mtime, tz=timezone.utc)
            ),
        })
    reports.sort(key=lambda r: r["mtime"], reverse=True)
    return reports


def _safe_report_dir(report_name: str) -> Path:
    safe = secure_filename(report_name)
    if not safe:
        abort(404)
    directory = LINEAGE_DIR / safe
    if not directory.exists() or not directory.is_dir():
        abort(404)
    return directory


def _compute_diagram_stats(mermaid_source: str) -> dict:
    if not mermaid_source:
        return {"sources": 0, "ctes": 0, "layout": "LR"}
    sources = 0
    ctes = 0
    layout = "LR"
    seen_nodes = set()
    for line in mermaid_source.splitlines():
        stripped = line.strip()
        if stripped.startswith("graph "):
            parts = stripped.split()
            if len(parts) >= 2:
                layout = parts[1]
            continue
        # Node declarations look like: src_foo[Label]
        # Edges look like: a --> b or a -.-> b
        if "[" in stripped and "-->" not in stripped and "-.->" not in stripped:
            node_id = stripped.split("[", 1)[0].strip()
            if not node_id or node_id in seen_nodes:
                continue
            seen_nodes.add(node_id)
            if node_id.startswith("src_"):
                sources += 1
            elif node_id.startswith("cte_"):
                ctes += 1
    return {"sources": sources, "ctes": ctes, "layout": layout}


def _render_markdown(content: str) -> str:
    if not content:
        return ""
    return md.markdown(content, extensions=["fenced_code", "tables"])


def save_sql_report(sql_text: str, filename: str, chart_type: str = "TD") -> dict:
    if not filename:
        filename = "uploaded_query.sql"

    safe_name = secure_filename(filename)
    if not safe_name:
        safe_name = "uploaded_query.sql"

    if not safe_name.lower().endswith(".sql"):
        safe_name += ".sql"

    report_name = Path(safe_name).stem
    report_dir = LINEAGE_DIR / report_name
    report_dir.mkdir(parents=True, exist_ok=True)

    sql_path = report_dir / safe_name
    sql_path.write_text(sql_text)

    render_lineage_report(sql_path, LINEAGE_DIR, graph_type=chart_type)
    diagram_path = report_dir / "diagram.mmd"

    readme_path = report_dir / "README.md"
    readme_content = readme_path.read_text() if readme_path.exists() else ""

    return {
        "report_dir": report_dir,
        "report_name": report_name,
        "sql_path": sql_path,
        "diagram_path": diagram_path,
        "mermaid_source": diagram_path.read_text(),
        "readme_content": readme_content,
        "chart_type": chart_type,
    }


def _base_context(active_report: Optional[str] = None) -> dict:
    return {
        "past_reports": list_reports(),
        "active_report": active_report,
        "sample_label": SAMPLE_REPORT_LABEL,
        "sample_sql": _read_sample_sql(),
    }


@app.route("/", methods=["GET", "POST"])
def index():
    sql_text = ""
    filename = ""
    mermaid_source = ""
    readme_content = ""
    readme_html = ""
    banner = None
    saved_path = None
    selected_chart_type = "LR"
    download_diagram = None
    download_readme = None
    report_name = None
    show_sample_banner = False

    if request.method == "POST":
        uploaded_file = request.files.get("sql_file")
        sql_text = request.form.get("sql_text", "").strip()
        filename = request.form.get("filename", "").strip()
        selected_chart_type = request.form.get("chart_type", "LR").strip().upper()

        if uploaded_file and uploaded_file.filename:
            uploaded_bytes = uploaded_file.read()
            try:
                sql_text = uploaded_bytes.decode("utf-8")
            except UnicodeDecodeError:
                sql_text = uploaded_bytes.decode("latin-1")
            filename = filename or uploaded_file.filename

        if not sql_text:
            banner = {"variant": "error", "text": "Please paste SQL or upload a .sql file."}
        else:
            try:
                result = save_sql_report(sql_text, filename, selected_chart_type)
            except Exception as exc:  # pragma: no cover - defensive
                banner = {"variant": "error", "text": f"Could not generate report: {exc}"}
            else:
                saved_path = result["report_dir"].relative_to(BASE_DIR)
                report_name = result["report_name"]
                download_diagram = url_for(
                    "download_artifact",
                    report_name=report_name,
                    filename="diagram.mmd",
                )
                download_readme = url_for(
                    "download_artifact",
                    report_name=report_name,
                    filename="README.md",
                )
                mermaid_source = result["mermaid_source"]
                readme_content = result["readme_content"]
                readme_html = _render_markdown(readme_content)
                banner = {
                    "variant": "success",
                    "text": f"Generated report saved to {saved_path}.",
                }
    else:
        # GET: pre-fill with sample on first visit (no reports yet)
        sample_sql = _read_sample_sql()
        if sample_sql:
            sql_text = sample_sql
            filename = SAMPLE_NAME
            show_sample_banner = True
            banner = {
                "variant": "info",
                "text": "This is a sample query. Hit Generate to see its lineage.",
            }

    context = _base_context(active_report=report_name)
    context.update({
        "sql_text": sql_text,
        "filename": filename,
        "mermaid_source": mermaid_source,
        "diagram_stats": _compute_diagram_stats(mermaid_source),
        "banner": banner,
        "saved_path": str(saved_path) if saved_path else None,
        "report_name": report_name,
        "download_diagram": download_diagram,
        "download_readme": download_readme,
        "readme_content": readme_content,
        "readme_html": readme_html,
        "chart_type": selected_chart_type,
        "show_sample_banner": show_sample_banner,
        "is_permalink": False,
    })
    return render_template("index.html", **context)


@app.route("/reports/<name>")
def view_report(name: str):
    directory = _safe_report_dir(name)
    safe_name = directory.name

    sql_path = directory / f"{safe_name}.sql"
    if sql_path.exists():
        sql_text = sql_path.read_text()
        sql_note = None
    else:
        # Try to find any .sql file in the folder
        any_sql = next((p for p in directory.iterdir() if p.suffix.lower() == ".sql"), None)
        if any_sql:
            sql_text = any_sql.read_text()
            sql_note = None
        else:
            sql_text = ""
            sql_note = "Source SQL is not stored for this report."

    diagram_path = directory / "diagram.mmd"
    mermaid_source = diagram_path.read_text() if diagram_path.exists() else ""

    readme_path = directory / "README.md"
    readme_content = readme_path.read_text() if readme_path.exists() else ""
    readme_html = _render_markdown(readme_content)

    banner = None
    if sql_note:
        banner = {"variant": "info", "text": sql_note}

    context = _base_context(active_report=safe_name)
    context.update({
        "sql_text": sql_text,
        "filename": safe_name,
        "mermaid_source": mermaid_source,
        "diagram_stats": _compute_diagram_stats(mermaid_source),
        "banner": banner,
        "saved_path": str((LINEAGE_DIR / safe_name).relative_to(BASE_DIR)),
        "report_name": safe_name,
        "download_diagram": url_for(
            "download_artifact", report_name=safe_name, filename="diagram.mmd"
        ) if diagram_path.exists() else None,
        "download_readme": url_for(
            "download_artifact", report_name=safe_name, filename="README.md"
        ) if readme_path.exists() else None,
        "readme_content": readme_content,
        "readme_html": readme_html,
        "chart_type": "LR",
        "show_sample_banner": False,
        "is_permalink": True,
    })
    return render_template("index.html", **context)


@app.route("/api/reports")
def api_reports():
    return jsonify(list_reports())


@app.route("/download/<report_name>/<filename>")
def download_artifact(report_name: str, filename: str):
    if filename not in {"diagram.mmd", "README.md"}:
        return "File not allowed", 403

    directory = LINEAGE_DIR / secure_filename(report_name)
    return send_from_directory(directory, filename, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True, port=8000)
