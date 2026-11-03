"""Collect application-owned error and analysis text, not returned user data."""
import ast,json
from pathlib import Path
root=Path(__file__).resolve().parents[2];path=root/'frontend/src/locales/ko.json';catalog=json.loads(path.read_text())
def message(node):
 if isinstance(node,ast.Constant) and isinstance(node.value,str):return node.value
 if isinstance(node,ast.JoinedStr):
  result='';index=0
  for value in node.values:
   if isinstance(value,ast.Constant):result+=str(value.value)
   else:result+='{'+str(index)+'}';index+=1
  return result
for file in (root/'backend/app').rglob('*.py'):
 tree=ast.parse(file.read_text())
 for node in ast.walk(tree):
  candidates=[]
  if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in {'HTTPException','ValueError'}:candidates=node.args
  if file.name in {'sql_analysis.py','charts.py','polars_charts.py','extended_analysis.py','analysis.py'} and isinstance(node,(ast.Constant,ast.JoinedStr)):candidates=[node]
  for candidate in candidates:
   text=message(candidate)
   if text and any('\uac00'<=c<='\ud7a3' for c in text) and len(text)<1800:catalog[text]=text
for value in ['캡처 시각 (UTC)','대시보드 버전','마지막 성공','빌드 중이거나 실패한 데이터셋은 마지막 성공 데이터를 사용합니다. 표는 현재 화면 범위를 포함합니다.']:
 catalog[value]=value
path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n');print('Messages with backend text:',len(catalog))
