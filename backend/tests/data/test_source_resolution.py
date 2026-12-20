"""DuckDB and Polars must enforce the same source graph and file boundaries."""
import polars as pl
import pytest
from fastapi import HTTPException

from app import engine, polars_engine, storage


@pytest.mark.parametrize("backend", [engine, polars_engine])
def test_source_bounds(backend, tmp_path, monkeypatch):
    root = tmp_path / "catalog"
    root.mkdir()
    monkeypatch.setattr(storage, "catalog_path", lambda: root / "catalog.sqlite3")
    monkeypatch.setattr(storage, "definition", lambda key: {"kind": "file", "path": key})
    outside = tmp_path / "outside.parquet"
    pl.DataFrame({"n": [1]}).write_parquet(outside)
    (root / "link").symlink_to(outside)
    (root / "local").write_bytes(outside.read_bytes())
    ancestors = {"parent"}
    for _ in range(2):
        backend.source("local", ancestors)
        assert ancestors == {"parent"}
    for name in ("../outside.parquet", "link", "missing"):
        with pytest.raises(HTTPException) as exc:
            backend.source(name, ancestors)
        assert exc.value.status_code == 404
    for stack in ({"local"}, set(range(12))):
        with pytest.raises(HTTPException) as exc:
            backend.source("local", stack)
        assert exc.value.status_code == 422


def test_profile_reuses_its_source_definition(tmp_path, monkeypatch):
    pl.DataFrame({"n": [1, 2]}).write_parquet(tmp_path / "local.parquet")
    monkeypatch.setattr(storage, "catalog_path", lambda: tmp_path / "catalog.sqlite3")
    calls = []

    def definition(identifier):
        calls.append(identifier)
        return {"kind": "file", "path": "local.parquet"}

    monkeypatch.setattr(storage, "definition", definition)
    assert polars_engine.profile("demo")["rows"] == 2
    assert calls == ["demo"]
