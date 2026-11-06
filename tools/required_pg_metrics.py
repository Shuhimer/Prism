"""Required PostgreSQL metric gates must execute; a skip is not success."""
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
NAMES={'test_pg_version_storage_authorization_and_bounded_catalog','test_pg_concurrent_revisions_have_single_winner'}


def main():
    path=ROOT/'.tools/acceptance/metric-postgres.xml';path.parent.mkdir(parents=True,exist_ok=True)
    result=subprocess.run([sys.executable,'-m','pytest','backend/tests/cluster/test_metric_catalog.py','-q','--junitxml',str(path)],cwd=ROOT)
    if result.returncode:return result.returncode
    cases=list(ET.parse(path).getroot().iter('testcase'))
    required=[case for case in cases if case.get('name') in NAMES]
    if {case.get('name') for case in required}!=NAMES or any(any(child.tag in {'skipped','failure','error'} for child in case) for case in required):
        print('Required PostgreSQL metric tests were skipped, missing or failed.',file=sys.stderr);return 1
    return 0


if __name__=='__main__':raise SystemExit(main())
