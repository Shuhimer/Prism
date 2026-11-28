from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.system import MAX_BYTES

client = TestClient(app)


def upload(data):
    return client.post("/api/analyze", files={"file": ("test.csv", data, "text/csv")})


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_numeric_summary_and_missing_values():
    response = upload(b"name,value\na,10\nb,20\nc,\n")
    assert response.status_code == 200
    result = response.json()
    assert result["rows"] == 3
    assert result["summary"] == [{"column": "value", "count": 2, "mean": 15.0, "min": 10.0, "max": 20.0}]
    assert result["columns"][1]["missing"] == 1
    assert result["preview"][2]["value"] is None


def test_non_finite_values_are_serializable():
    response = upload(b"value\ninf\n-inf\n1\n")
    assert response.status_code == 200
    assert response.json()["summary"][0]["mean"] == 1.0
    assert response.json()["preview"][0]["value"] is None


def test_text_only_csv():
    assert upload(b"name\nalice\nbob\n").json()["summary"] == []


def test_invalid_csv():
    for data in [b"", b"value\n", b"\xff\xfe", b'name,value\n"unfinished']:
        assert upload(data).status_code == 422


def test_large_upload():
    assert upload(b"a" * (MAX_BYTES + 1)).status_code == 413


def test_dimensions_and_preview_limit():
    assert upload(b"value\n" + b"1\n" * 50_001).status_code == 422
    wide = (",".join(f"c{i}" for i in range(101)) + "\n" + ",".join("1" for _ in range(101))).encode()
    wide_response = upload(wide)
    assert wide_response.status_code == 200
    assert len(wide_response.json()["columns"]) == 101
    assert len(wide_response.json()["preview"][0]) == 100
    assert wide_response.json()["preview_truncated_columns"] is True
    response = upload(b"value\n" + b"1\n" * 101)
    assert response.json()["rows"] == 101
    assert len(response.json()["preview"]) == 100
    assert response.json()["summary"][0]["count"] == 101


def test_included_sample_matches_documented_results():
    sample = Path(__file__).resolve().parents[3] / "docs/product/examples/sales-demo.csv"
    response = upload(sample.read_bytes())
    assert response.status_code == 200
    result = response.json()
    assert result["rows"] == 1440
    assert len(result["columns"]) == 6
    assert len(result["summary"]) == 2
    stats = {item["column"]: item for item in result["summary"]}
    assert stats["매출"]["mean"] == pytest.approx(109.8225)
    assert stats["이익"]["mean"] == pytest.approx(27.0448611111, abs=0.00005)
