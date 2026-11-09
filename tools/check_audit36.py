"""Validate the review ledger's completion rules; this does not rerun product tests."""
import argparse,json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ledger',type=Path,required=True,help='Path to a locally retained audit36-progress.json; generated receipts are not committed.')
    parser.add_argument('--allow-incomplete',action='store_true')
    args=parser.parse_args()
    ledger=json.loads(args.ledger.read_text())
    assert ledger['rule']['max_rounds']==50 and ledger['rule']['clean_consecutive']==3
    domains=ledger['domains']
    assert sorted(d['id'] for d in domains)==list(range(1,37))
    closed=[]
    for domain in domains:
        if domain['status'] not in {'completed','completed_with_limitations'}:
            assert args.allow_incomplete,f"Domain {domain['id']:02} is {domain['status']}"
            continue
        assert isinstance(domain['rounds'],int) and 3<=domain['rounds']<=50
        assert domain['clean_streak']==3
        assert domain.get('closing_rounds')==list(range(domain['rounds']-2,domain['rounds']+1))
        assert (ROOT/'docs/validation'/domain['report']).is_file()
        if domain['status']=='completed_with_limitations':assert domain.get('limitations')
        closed.append(domain)
    print(f"{len(closed)}/36 domains reviewed; {sum(d['rounds'] for d in closed)} whole-domain rounds; every closed domain has 3 consecutive clean rounds.")
    for domain in domains:
        if domain['status']=='completed_with_limitations':print(f"{domain['id']:02}: conditional acceptance: "+'; '.join(domain['limitations']))
    return 0

if __name__=='__main__':raise SystemExit(main())
