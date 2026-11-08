import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import type {AnalysisResult} from '../../types';
import {ksMethodLabel,ksStatusLabel,type KsGroup} from './ksPresentation';
import {ScopeReceipt} from './ScopeReceipt';
import {Table} from '../../components';
const sizes=(group:KsGroup)=>[group.source_rows,group.eligible_rows,group.selected_rows].map(value=>typeof value==='number'?number(value):'—').join(' / ');
export function KsReceipt({result,compact=false,disclosed=false,context}:{result:AnalysisResult;compact?:boolean;disclosed?:boolean;context?:ReactNode}){
 const receipt=result.ks_test;
 if(result.method!=='ks_2samp'||!receipt)return null;
 if(compact){
  const sampled=receipt.group_counts?.some(group=>typeof group.eligible_rows==='number'&&group.selected_rows<group.eligible_rows);
  const groups=(sampled?`${t('Sampled result')} · `:'')+(receipt.group_counts?.map(group=>`${JSON.stringify(group.label)} · n=${number(group.selected_rows)}`).join(' → ')||'');
  const changed=receipt.requested_p_method!=='auto'&&receipt.requested_p_method!==receipt.actual_p_method;
  return <div className="analysis-compact-receipt" role="note" data-ks-receipt="true"><div className="compact-receipt-line"><span title={groups}>{groups}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary><KsReceipt result={result} disclosed/><ScopeReceipt value={result.automatic_selection}/>{context}</details></div>
   {receipt.p_status&&receipt.p_status!=='finite'&&<strong>{t(ksStatusLabel(receipt.p_status))}</strong>}
   {(changed||receipt.fallback_reason)&&<strong>{t('Requested calculation')}: {t(ksMethodLabel(receipt.requested_p_method))} → {t('Applied calculation')}: {t(ksMethodLabel(receipt.actual_p_method))}</strong>}
  </div>;
 }

 return <div className="ks-receipt fisher-inference" role="note" data-ks-receipt={disclosed?undefined:"true"}>
  <span>{t('Group sizes: source / eligible / selected rows')}</span>
  {receipt.group_counts?.map((group,index)=><span key={index}>{t(index===0?'First group (CDF)':'Second group (CDF)')}: {JSON.stringify(group.label)} · {sizes(group)}</span>)}
  <span>{t('Requested calculation')}: {t(ksMethodLabel(receipt.requested_p_method))} · {t('Applied calculation')}: {t(ksMethodLabel(receipt.actual_p_method))}</span>
  {receipt.fallback_reason&&<span>{t('Exact calculation replaced an unavailable asymptotic approximation.')}</span>}
  <span>{t(receipt.alternative==='less'?'F(first) < F(second)':receipt.alternative==='greater'?'F(first) > F(second)':'The distributions differ')}</span>
  {receipt.statistic!==0&&receipt.gap&&<span>{t('Maximum ECDF gap location')}: {String(receipt.gap.location)} · {t('Signed F(first) − F(second)')}: {number(receipt.gap.signed_gap)}</span>}
  {receipt.statistic===0&&<span>{t('No observed ECDF gap')}</span>}
  {receipt.p_status&&receipt.p_status!=='finite'&&<strong>{t(ksStatusLabel(receipt.p_status))}</strong>}
  {receipt.ties_present&&<span>{t('Ties or discrete values · review continuous-null calibration')}</span>}
  {receipt.ecdf_display?.mode==='thinned'&&<span>{t('ECDF display is thinned; test statistics use all selected observations.')}</span>}
 </div>;
}
export function KsGroupOrder({checks}:{checks:{column:string;group_counts?:KsGroup[]}[]}){
 const valid=checks.filter(check=>check.group_counts?.length===2);
 if(!valid.length)return null;
 const same=new Set(valid.map(check=>JSON.stringify(check.group_counts!.map(group=>group.label)))).size===1;
 return <div className="ks-group-order" role="note" data-ks-group-order="true">
  {same?<p>{t('First group (CDF)')}: {JSON.stringify(valid[0].group_counts![0].label)} · {t('Second group (CDF)')}: {JSON.stringify(valid[0].group_counts![1].label)}</p>:<p>{t('Group ordering varies by measured column; inspect each column’s scope.')}</p>}
  {valid.length>1&&<details open={!same}><summary>{t('Per-column group scope')}</summary><p>{t('Group sizes: source / eligible / selected rows')}</p><Table columns={['Measured column','First group (CDF)','Second group (CDF)','First group sizes','Second group sizes']} translateHeaders rows={valid.map(check=>({'Measured column':check.column,'First group (CDF)':JSON.stringify(check.group_counts![0].label),'Second group (CDF)':JSON.stringify(check.group_counts![1].label),'First group sizes':sizes(check.group_counts![0]),'Second group sizes':sizes(check.group_counts![1])}))}/></details>}
 </div>;
}
