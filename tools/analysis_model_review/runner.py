"""Resumable sequential runner. Only completed checks count as a clean round."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))

from app import storage
from .cases import CANONICAL, frame
from .checks import run_round


def fingerprint():
    digest = hashlib.sha256()
    roots = [ROOT / 'backend/app', ROOT / 'frontend/src/features/analytics', ROOT / 'tools/analysis_model_review']
    files = []
    for root in roots:
        files.extend(path for path in root.rglob('*') if path.is_file() and '__pycache__' not in path.parts)
    files.extend([ROOT / 'frontend/src/Analysis.tsx', ROOT / 'frontend/src/AnalysisCompare.tsx'])
    for path in sorted(set(files)):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def production_fingerprint():
    """Hash application/UI behavior separately from the review oracle."""
    digest = hashlib.sha256()
    roots = [ROOT / 'backend/app', ROOT / 'frontend/src/features/analytics']
    files = []
    for root in roots:
        files.extend(path for path in root.rglob('*') if path.is_file() and '__pycache__' not in path.parts)
    files.extend([ROOT / 'frontend/src/Analysis.tsx', ROOT / 'frontend/src/AnalysisCompare.tsx'])
    for path in sorted(set(files)):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def events(path):
    if not path.exists(): return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def latest_for(records, method):
    by_round = {}
    for row in records:
        if row.get('method') == method and row.get('status') in {'passed','failed','aborted_code_changed','harness_oracle_issue'}:
            by_round[row['round']] = row
    return [row for number, row in sorted(by_round.items()) if row['status'] != 'harness_oracle_issue']


def equivalent_oracle_source(records, method, source, production):
    for row in records:
        if row.get('status') != 'oracle_equivalence': continue
        if (row.get('old_source_fingerprint') == source and
            row.get('new_source_fingerprint') == fingerprint() and
            row.get('production_fingerprint') == production and
            method not in row.get('affected_methods', [])):
            return True
    return False


def clean_streak(records, method, source, production):
    rows = latest_for(records, method)
    streak = 0
    expected_round = rows[-1]['round'] if rows else None
    for row in reversed(rows):
        matches = row.get('source_fingerprint') == source or equivalent_oracle_source(
            records, method, row.get('source_fingerprint'), production)
        if row['status'] != 'passed' or not matches or row['round'] != expected_round:
            break
        streak += 1
        expected_round -= 1
    return streak


def write(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n')


def qualification_ready(path, methods, source):
    if not path.exists(): return False
    current = {}
    for row in events(path):
        if row.get('source_fingerprint') == source and row.get('status') in {'passed','failed','harness_oracle_issue'}:
            current[(row.get('method'),row.get('profile_number'))] = row
    return all(current.get((method, profile),{}).get('status') == 'passed'
               for method in methods for profile in (1,2,3))


def preparation_ready(path, methods):
    """No-credit prep can span fix fingerprints; formal rounds still require current code."""
    current = {}
    for row in events(path):
        if row.get('method') in methods and row.get('profile_number') in (1,2,3) and row.get('status') in {
            'passed','failed','harness_oracle_issue','prep_test_resolution'
        }:
            current[(row['method'],row['profile_number'])] = row
    unresolved = [(method,profile,current.get((method,profile),{}).get('status'))
                  for method in methods for profile in (1,2,3)
                  if current.get((method,profile),{}).get('status') not in {'passed','prep_test_resolution'}]
    return not unresolved, unresolved


def qualify(args, selected, path, source):
    ledger = path.with_name(path.stem + '-qualification.jsonl')
    previous = events(ledger)
    failures = []
    for method in selected:
        for profile_number in (1,2,3):
            latest = next((row for row in reversed(previous) if row.get('method') == method and row.get('profile_number') == profile_number),None)
            if latest and latest.get('status') == 'passed' and (not args.fresh_qualification or latest.get('source_fingerprint') == source):
                continue
            if latest and latest.get('status') == 'failed' and latest.get('source_fingerprint') == source:
                failures.append(f'{method} profile {profile_number}: {latest.get("failure")}')
                continue
            round_number = profile_number
            data = frame(round_number)
            with tempfile.TemporaryDirectory(prefix='analysis-model-qualification-') as directory:
                storage.DB_PATH = Path(directory) / 'catalog.sqlite'
                dataset = storage.save(f'qualify-{method}-profile-{profile_number}',data)
                if fingerprint() != source:
                    print('QUALIFICATION PAUSED: source fingerprint changed before review')
                    return 1
                try:
                    facts = run_round(dataset['id'],method,round_number,len(data),fit=False)
                    if fingerprint() != source:
                        status='aborted_code_changed'; failure='source changed during qualification'
                    else:
                        status='passed'; failure=None
                except BaseException as error:
                    status='failed';failure=f'{type(error).__name__}: {error}';facts=None
            row={'status':status,'method':method,'profile_number':profile_number,
                 'profile_id':f'adversarial-{profile_number}-seed-{901+1000*(round_number-1)}',
                 'source_fingerprint':source,'failure':failure,'checks':facts,
                 'qualified_at':datetime.now(timezone.utc).isoformat()}
            write(ledger,row);previous.append(row)
            if status == 'aborted_code_changed':
                print('QUALIFICATION PAUSED: source changed during this profile; no result was qualified')
                return 1
            if status == 'failed':
                failures.append(f'{method} profile {profile_number}: {failure}')
                print(f'QUALIFICATION FAIL {method} profile {profile_number}: {failure}')
            else:
                print(f'QUALIFIED {method} profile {profile_number}/3: preflight, arity, types, roles, recommendations')
    if set(selected) == set(CANONICAL) and qualification_ready(ledger,selected,source):
        print(f'QUALIFICATION COMPLETE {len(selected)} methods × 3 profiles; no model-fit credit; evidence: {ledger}')
    else:
        print(f'QUALIFICATION COVERAGE {len(selected)} methods; stale profiles require --fresh-qualification before formal credit; evidence: {ledger}')
    if failures:
        print(f'QUALIFICATION FAILURES {len(failures)}:')
        for failure in failures: print('  ' + failure)
        return 1
    return 0


def run(args):
    selected = args.methods or CANONICAL
    if args.through_method:
        if args.methods: raise ValueError('--through-method cannot be combined with --methods')
        if args.through_method not in CANONICAL: raise ValueError('Unknown canonical method: ' + args.through_method)
        selected = CANONICAL[:CANONICAL.index(args.through_method)+1]
    unknown = set(selected) - set(CANONICAL)
    if unknown: raise ValueError('Unknown canonical method(s): ' + ', '.join(sorted(unknown)))
    if len(set(selected)) != len(selected): raise ValueError('--methods contains duplicates')
    path = Path(args.output)
    if args.methods and path.name == 'analysis-model-review.jsonl': path = path.with_name('analysis-model-review-subset.jsonl')
    rows = events(path)
    source = fingerprint()
    production = production_fingerprint()
    if args.qualify:
        return qualify(args,selected,path,source)
    qualification_ledger = path.with_name(path.stem + '-qualification.jsonl')
    ready, unresolved = preparation_ready(qualification_ledger,selected)
    if not ready:
        print(f'BLOCKED: resolve no-fit preparation cases before formal fits: {unresolved[:12]}')
        return 1
    for method in selected:
        streak = clean_streak(rows, method, source, production)
        if streak >= args.clean_rounds:
            print(f'PASS {method}: three clean rounds already recorded')
            continue
        previous = latest_for(rows, method)
        last = previous[-1] if previous else None
        if last and last['status'] == 'failed' and last.get('source_fingerprint') == source:
            print(f'PAUSED {method}: recorded failure remains; fix code or explicitly edit the review ledger')
            return 1
        round_number = (max((row['round'] for row in rows if row.get('method') == method and isinstance(row.get('round'), int)), default=0) + 1)
        if round_number > args.max_rounds:
            print(f'PAUSED {method}: reached maximum {args.max_rounds} rounds without {args.clean_rounds} consecutive clean rounds')
            return 1
        while round_number <= args.max_rounds and streak < args.clean_rounds:
            data = frame(round_number)
            with tempfile.TemporaryDirectory(prefix='analysis-model-review-') as directory:
                storage.DB_PATH = Path(directory) / 'catalog.sqlite'
                dataset = storage.save(f'audit-{method}-round-{round_number}', data)
                round_source = fingerprint()
                if round_source != source:
                    print(f'PAUSED {method}: review sources changed before round {round_number} began; restart against the current fingerprint')
                    return 1
                try:
                    facts = run_round(dataset['id'], method, round_number, len(data), data=data)
                    if fingerprint() != round_source:
                        record = {'status':'aborted_code_changed','method':method,'round':round_number,
                                  'profile_id':f'adversarial-{(round_number-1)%3+1}-seed-{901+1000*(round_number-1)}',
                                  'source_fingerprint':round_source,'failure':'review source changed during this round'}
                        write(path, record)
                        print(f'PAUSED {method}: code changed during round {round_number}; this round is not clean')
                        return 1
                    record = {'status':'passed','method':method,'round':round_number,
                              'profile_id':f'adversarial-{(round_number-1)%3+1}-seed-{901+1000*(round_number-1)}',
                              'source_fingerprint':source,'checks':facts,
                              'checked_at':datetime.now(timezone.utc).isoformat()}
                except BaseException as error:
                    record = {'status':'failed','method':method,'round':round_number,
                              'profile_id':f'adversarial-{(round_number-1)%3+1}-seed-{901+1000*(round_number-1)}',
                              'source_fingerprint':source,'failure':f'{type(error).__name__}: {error}',
                              'checked_at':datetime.now(timezone.utc).isoformat()}
                    write(path, record)
                    print(f'FAIL {method} round {round_number}: {record["failure"]}')
                    return 1
            write(path, record); rows.append(record)
            streak = clean_streak(rows, method, source, production); round_number += 1
            print(f'PASS {method} round {record["round"]}: clean streak {streak}/{args.clean_rounds}')
        if streak < args.clean_rounds:
            return 1
    print(f'COMPLETE {len(selected)} methods; evidence: {path}')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume', action='store_true', help='Continue the primary JSONL ledger (default behavior).')
    parser.add_argument('--output', default='/tmp/analysis-model-review/analysis-model-review.jsonl')
    parser.add_argument('--methods', nargs='*', help='Verify a subset in an isolated subset ledger; not canonical completion credit.')
    parser.add_argument('--through-method', help='Run canonical order through this method using the primary ledger.')
    parser.add_argument('--max-rounds', type=int, default=30)
    parser.add_argument('--clean-rounds', type=int, default=3)
    parser.add_argument('--qualify', action='store_true', help='Check all selected profiles, preflight shapes/types/roles and recommendations; no fit and no round credit.')
    parser.add_argument('--fresh-qualification', action='store_true', help='Recheck all profiles under the current source fingerprint; use after exploration and code freeze.')
    args = parser.parse_args()
    if not 1 <= args.max_rounds <= 30: parser.error('--max-rounds must be 1..30')
    if not 1 <= args.clean_rounds <= args.max_rounds: parser.error('clean rounds must be within max rounds')
    if args.fresh_qualification and not args.qualify: parser.error('--fresh-qualification requires --qualify')
    raise SystemExit(run(args))


if __name__ == '__main__': main()
