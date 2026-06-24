import io
import json
import shutil
import uuid
from pathlib import Path

import pytest

from src.webapp import app, LINEAGE_DIR


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture
def temp_report_name():
    """Yield a unique report stem; clean up its lineage dir afterwards."""
    name = f"testsTempQ{uuid.uuid4().hex[:8]}"
    yield name
    report_dir = LINEAGE_DIR / name
    if report_dir.exists():
        shutil.rmtree(report_dir, ignore_errors=True)


SAMPLE_SQL_MARKER = "WITH customer_orders"


def test_index_get_returns_200_and_lists_reports(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    # Existing seed report should appear in the rail
    assert "q01_pricing_summary" in body


def test_index_get_prefills_sample_sql(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert SAMPLE_SQL_MARKER in body


def test_index_post_with_sql_text_generates_report(client, temp_report_name):
    sql = "SELECT a FROM cust_mstr AS c;"
    resp = client.post(
        "/",
        data={"sql_text": sql, "filename": temp_report_name, "chart_type": "TD"},
    )
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "banner-success" in body
    assert "Generated report saved to" in body
    assert "graph " in body  # mermaid block rendered
    assert (LINEAGE_DIR / temp_report_name / "diagram.mmd").exists()


def test_index_post_with_uploaded_file_generates_report(client, temp_report_name):
    sql_bytes = b"SELECT b FROM ord_hdr_dtl AS o;"
    data = {
        "filename": temp_report_name,
        "chart_type": "TD",
        "sql_file": (io.BytesIO(sql_bytes), f"{temp_report_name}.sql"),
    }
    resp = client.post("/", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "banner-success" in body
    assert (LINEAGE_DIR / temp_report_name / "diagram.mmd").exists()


def test_index_post_empty_shows_error_banner(client):
    resp = client.post("/", data={"sql_text": "", "filename": ""})
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "banner-error" in body
    assert "Please paste SQL or upload a .sql file." in body


def test_index_post_chart_type_lr_writes_graph_lr(client, temp_report_name):
    sql = "SELECT a FROM cust_mstr AS c;"
    resp = client.post(
        "/",
        data={"sql_text": sql, "filename": temp_report_name, "chart_type": "LR"},
    )
    assert resp.status_code == 200
    mmd = (LINEAGE_DIR / temp_report_name / "diagram.mmd").read_text()
    assert "graph LR" in mmd


def test_view_report_existing_returns_200_with_artifacts(client):
    resp = client.get("/reports/q01_pricing_summary")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    expected_diagram = (LINEAGE_DIR / "q01_pricing_summary" / "diagram.mmd").read_text()
    expected_readme = (LINEAGE_DIR / "q01_pricing_summary" / "README.md").read_text()
    # Pick distinctive substrings from each
    diagram_marker = next(
        line for line in expected_diagram.splitlines() if line.strip().startswith("graph ")
    )
    readme_marker = next(
        line for line in expected_readme.splitlines() if line.strip()
    )
    assert diagram_marker in body
    assert readme_marker.strip() in body


def test_view_report_missing_returns_404(client):
    resp = client.get("/reports/definitely_not_a_real_report_xyz")
    assert resp.status_code == 404


def test_api_reports_returns_json_list_with_seed(client):
    resp = client.get("/api/reports")
    assert resp.status_code == 200
    assert resp.is_json or "application/json" in resp.content_type
    payload = json.loads(resp.get_data(as_text=True))
    assert isinstance(payload, list)
    names = [item["name"] for item in payload]
    assert "q01_pricing_summary" in names
    # Verify shape matches list_reports() output
    for item in payload:
        assert "name" in item
        assert "mtime" in item
        assert "relative_time" in item


def test_download_diagram_mmd_returns_file(client):
    resp = client.get("/download/q01_pricing_summary/diagram.mmd")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "graph " in body


def test_download_readme_returns_file(client):
    resp = client.get("/download/q01_pricing_summary/README.md")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert len(body) > 0


def test_download_disallowed_filename_is_rejected(client):
    resp = client.get("/download/q01_pricing_summary/evil.txt")
    assert resp.status_code == 403


def test_static_css_returns_200_with_css_content_type(client):
    resp = client.get("/static/app.css")
    assert resp.status_code == 200
    assert "text/css" in resp.content_type
