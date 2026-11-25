import {useMemo,useState} from 'react';
import type {AnalysisResult,Dataset} from '../../types';
import {t} from '../../i18n';

type Props = {
  result: AnalysisResult;
  dataset: Dataset;
  limit: number;
  openRegression: (inputs:{target:string;features:string[]})=>void;
};

export function ScreeningHandoff({result,dataset,limit,openRegression}:Props){
  const target=result.parameters.target;
  const ranked=useMemo(()=>{
    const numeric=new Set(dataset.columns.filter(column=>column.numeric).map(column=>column.name));
    const scores=result.tables.find(table=>table.columns.includes('mutual_information'))?.rows??[];
    return scores.flatMap(row=>typeof row.feature==='string' && numeric.has(row.feature) &&
      row.feature!==target && typeof row.mutual_information==='number' && Number.isFinite(row.mutual_information)
      ? [row.feature] : []);
  },[dataset.columns,result.tables,target]);
  const maximum=Math.min(limit,ranked.length);
  const [count,setCount]=useState(()=>String(Math.min(5,maximum)));
  if(!target || !maximum || !dataset.columns.some(c=>c.numeric&&c.name===target))return null;
  const n=Number(count);
  return <details className="feature-recommendation">
    <summary>{t('Use ranked predictors in linear regression')}</summary>
    <p className="small-note">{t('This opens a new setup on the current dataset. Review the predictors and evaluate on data kept separate from screening.')}</p>
    <label className="field"><span>{t('Top ranked columns')}</span><input type="number" min={1} max={maximum} value={count} onChange={e=>setCount(e.target.value)}/></label>
    <button className="button" type="button" disabled={!Number.isInteger(n)||n<1||n>maximum}
      onClick={()=>openRegression({target,features:ranked.slice(0,n)})}>{t('Go straight to linear regression')}</button>
  </details>;
}
