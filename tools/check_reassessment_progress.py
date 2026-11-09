"""Verify actual five-perspective review receipts and independent stop counters."""
from pathlib import Path
import argparse
import hashlib
import json




def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence',type=Path,required=True,help='Directory containing locally retained progress.json and review receipts.')
    EVIDENCE=parser.parse_args().evidence.resolve()
    progress = json.loads((EVIDENCE / 'progress.json').read_text())
    procedure = progress['procedure']
    perspectives = procedure['perspectives']
    assert len(set(perspectives)) == len(perspectives) == 5
    for name, area in progress['areas'].items():
        streak = 0
        rounds = area['rounds']
        for index, review in enumerate(rounds, 1):
            assert review['round'] == index, (name, 'nonsequential round', index)
            assert index <= procedure['maximum_rounds_per_area']
            expected = {f'{name}/r{index:02d}/{role}.md' for role in perspectives}
            responses = review['canonical_responses']
            assert len(responses) == 5 and {r['path'] for r in responses} == expected
            for response in responses:
                source = (EVIDENCE / response['path']).read_bytes()
                assert len(source) > 100
                actual = hashlib.sha256(source).hexdigest()
                assert actual == response['sha256'], (response['path'], 'digest mismatch')
                if 'initial_recorded_sha256' in response:
                    assert response.get('receipt_reconciliation'), 'Missing amendment provenance'
            assert review['outcome'] in {'pass', 'change_needed'}
            streak = streak + 1 if review['outcome'] == 'pass' else 0
            assert streak < procedure['early_stop_consecutive_passes'] or index == len(rounds), (
                name, 'review continued after early stop')
        assert area['consecutive_passes'] == streak
        stopped = streak >= procedure['early_stop_consecutive_passes']
        maximum = len(rounds) == procedure['maximum_rounds_per_area']
        expected_status = 'early_stopped' if stopped else 'maximum_reached' if maximum else 'reviewing'
        assert area['status'] == expected_status, (name, 'incorrect stop status')
        assert area['active_round'] == (None if stopped or maximum else len(rounds) + 1)
        print(f'{name}: {len(rounds)} actual rounds, {streak} consecutive PASS, {expected_status}')
    print('All recorded five-perspective responses and SHA-256 receipts verified.')


if __name__ == '__main__':
    main()
