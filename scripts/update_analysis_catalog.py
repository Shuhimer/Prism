"""Generate frontend taxonomy/order from the server's executable method registry."""
import argparse
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]


def outputs():
    registry=runpy.run_path(str(ROOT/'backend/app/features/analytics/methodology.py'))
    categories=registry['CATEGORIES'];methods=[method for group in categories for method in group['methods']]
    if len(methods)!=len(set(methods)):raise ValueError('Every executable method needs one primary category.')
    guidance=runpy.run_path(str(ROOT/'backend/app/features/analytics/guidance/__init__.py'))
    guidance['validate_specification'](set(methods))
    sample=runpy.run_path(str(ROOT/'backend/app/features/analytics/sample_requirements.py'))
    data=json.dumps({'categories':categories,'additional_methods':registry['ADDITIONAL_METHODS'],'methodology':registry['methodology_catalog'](),'guidance':guidance['specification'](),'sample_requirements':sample['sample_requirements'](categories,registry['ADDITIONAL_METHODS'])},ensure_ascii=False,indent=2)+'\n'
    order='export const popularAnalyses:readonly AnalysisMethod[] = [\n'+''.join('  '+','.join(repr(method) for method in group['methods'])+',\n' for group in categories)+'];'
    path=ROOT/'frontend/src/features/workbench/popularOrder.ts'
    source=path.read_text()
    start=source.index('export const popularAnalyses')
    end=source.index('\n',source.index('\n]',start)+1)
    updated=source[:start]+order+source[end:]
    return {ROOT/'frontend/src/features/analytics/analysisCatalog.generated.json':data,path:updated}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    for path,content in outputs().items():
        if args.check:
            if not path.exists() or path.read_text()!=content:raise SystemExit('Run python scripts/update_analysis_catalog.py')
        else:path.write_text(content)
    print('Analysis taxonomy and within-category order are current.')


if __name__=='__main__':main()
