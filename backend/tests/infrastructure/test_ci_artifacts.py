"""CI diagnostics preserve evidence without publishing runtime credentials."""
import importlib.util
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]


def test_cluster_artifacts_allowlist_and_sanitized_junit(tmp_path):
    source=tmp_path/'raw';source.mkdir()
    (source/'worker.log').write_text('started\npostgresql://user:credential@internal/db\nAuthorization: Bearer private-token\ncompleted\n')
    (source/'env.json').write_text('private-token')
    outside=tmp_path/'outside.log';outside.write_text('private-token')
    (source/'linked.log').symlink_to(outside)
    junit=tmp_path/'junit.xml';junit.write_text('<testsuite><testcase name="failed"><failure>http://private-host/path password=credential</failure></testcase></testsuite>')
    output=tmp_path/'out'
    subprocess.run([sys.executable,str(ROOT/'tools/collect_cluster_artifacts.py'),'--source',str(source),'--output',str(output),'--junit',str(junit)],check=True,cwd=tmp_path)
    assert {p.name for p in output.iterdir()}=={'worker.log','junit.xml'}
    text=(output/'worker.log').read_text()
    assert 'completed' in text and 'credential' not in text and 'private-token' not in text and 'internal' not in text
    assert ET.parse(output/'junit.xml').find('.//failure') is not None
    assert 'private-host' not in (output/'junit.xml').read_text()
