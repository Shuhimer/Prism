"""Run an individual full visual-domain review case on an isolated API/private build."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from audit36_visual_fixture import server,ROOT
p=argparse.ArgumentParser();p.add_argument('--domain',required=True,type=int);p.add_argument('--round',required=True,type=int);p.add_argument('--output',required=True,type=Path);args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)

def main():
 if args.domain==11:
  import builder_review_browser as builder
  with server(args.output) as url:
   if args.round<=4:builder.run_browser(url,None,args.output,20)
   if args.round>=3:
    from audit36_builder_edges import run
    run(url,args.output,args.round)
 elif args.domain==22:
  from audit36_metrics_browser import run
  with server(args.output) as url:
   run(url,args.output,args.round,probe=args.round==1)
   if args.round>=4:
    from audit36_builder_edges import run as chart_edges
    chart_edges(url,args.output,args.round+4)
 elif args.domain==23:
  from dashboard_review_browser import run
  with server(args.output) as url:
   run(url,None,args.output,2400+args.round)
   if args.round>=2:
    from audit36_canvas_edges import run as edges
    edges(url,args.output,args.round)
 elif args.domain==24:
  with server(args.output) as url:
   if args.round>=2:
    from dashboard_review_browser import run as canvas
    from audit36_canvas_edges import run as canvas_edges
    canvas_out=args.output/'canvas';canvas_out.mkdir(exist_ok=True)
    canvas(url,None,canvas_out,2400+args.round);canvas_edges(url,canvas_out,args.round+2)
   for tool,extra in [('context_interactions_browser.py',['--output',str(args.output/'context'),*(['--dashboard-only'] if args.round>=2 else [])]),('relationships_browser.py',['--output',str(args.output/'relationships')])]:
    subprocess.run([sys.executable,str(ROOT/'tools'/tool),'--url',url,*extra],check=True)
   from audit36_interaction_edges import run as edges
   edges(url,args.output,args.round)
 elif args.domain==25:
  from dashboard_review_browser import run as canvas
  from audit36_report_browser import run as report
  with server(args.output) as url:
   canvas_out=args.output/'dashboard';canvas_out.mkdir(exist_ok=True)
   canvas(url,None,canvas_out,2400+args.round)
   report(url,args.output,args.round,probe=args.round==1)
   if args.round>=2:
    from audit36_export_edges import run as export_edges
    export_edges(url,args.output/'export-scope',args.round)
 else:raise ValueError(args.domain)
 if args.domain==25:
  with (args.output/'frontend-tests.log').open('w') as log:subprocess.run(['node','--test',*map(str,(ROOT/'frontend/tests/dashboard').glob('*.test.mjs'))],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
  with (args.output/'backend-tests.log').open('w') as log:subprocess.run([sys.executable,'-m','pytest','backend/tests/contracts/test_workspace.py','-k','export','-q'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
 if args.domain==25:
  with (args.output/'xlsx-tests.log').open('w') as log:subprocess.run([sys.executable,'-m','pytest','backend/tests/data/test_xlsx_contract.py','-q'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
 if args.domain in [23,24]:
  with (args.output/'frontend-tests.log').open('w') as log:subprocess.run(['node','--test',*map(str,(ROOT/'frontend/tests/dashboard').glob('*.test.mjs'))],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
  with (args.output/'backend-tests.log').open('w') as log:subprocess.run([sys.executable,'-m','pytest','backend/tests/dashboard/test_canvas_board.py','backend/tests/dashboard/test_interactions.py',*(['backend/tests/relationships/test_relationships.py','backend/tests/dashboard/test_shared_saved_filters.py'] if args.domain==24 else []),'-q'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
 if args.domain in [11,22]:
  tests=['backend/tests/dashboard/test_chart_catalog.py','backend/tests/dashboard/test_temporal_charts.py','backend/tests/dashboard/test_point_sampling.py'] if args.domain==11 else ['backend/tests/metrics/test_metric_catalog.py',*(['backend/tests/dashboard/test_chart_catalog.py','backend/tests/dashboard/test_temporal_charts.py','backend/tests/dashboard/test_point_sampling.py'] if args.round>=4 else [])]
  with (args.output/'frontend-tests.log').open('w') as log:subprocess.run(['node','--test',*map(str,(ROOT/'frontend/tests/charts').glob('*.test.mjs'))],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
  with (args.output/'backend-tests.log').open('w') as log:subprocess.run([sys.executable,'-m','pytest',*tests,'-q'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True)
 (args.output/'round.json').write_text(json.dumps({'domain':args.domain,'round':args.round,'actual_ui':True,'real_api':True,'private_build':True,'test_result':'passed'},indent=2)+'\n')
if __name__=='__main__':main()
