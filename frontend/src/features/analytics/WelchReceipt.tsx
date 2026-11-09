import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {AnalysisResult,WelchGroup} from '../../types';
import {welchStatus} from './welchPresentation';
export function WelchReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const receipt=result.welch_test,family=result.multiple_testing,c=result.welch_contrasts;if(result.method!=='welch_anova')return null;
 const unavailableFamily=family?.status==='no_available_p_values'?<strong>{t('Omnibus Holm family')}: {t('No available p-values')}</strong>:null;
 const pairSummary=c?`${t('Pairwise Holm')}: ${c.available_p_values}/${c.requested_comparisons} · ${Number((c.confidence_level*100).toPrecision(6))}% ${t('Pointwise mean interval')}`:null;
 const details=<>{family&&<p>{t('Omnibus Holm family')}: {family.available_p_values}/{family.family_size}</p>}{c&&<><p>{t('Pairwise mean contrasts')} · {t('Requested pairwise comparisons')}: {c.requested_comparisons} · {t('Unavailable')}: {c.unavailable_comparisons}</p><p>{t('Holm across all selected features and group pairs')}. {t('Confidence intervals are pointwise, not simultaneous. Contrasts do not require a significant omnibus test.')}</p></>}{context}</>;
 if(!receipt)return (family||c)?<div className="analysis-compact-receipt" data-welch-contrasts={c?'true':undefined}><div className="compact-receipt-line"><span>{pairSummary||`${t('Omnibus Holm family')}: ${family?.available_p_values}/${family?.family_size}`}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary>{details}</details></div>{unavailableFamily}</div>:null;
 return <div className="analysis-compact-receipt" role="note" data-welch-receipt="true" data-welch-contrasts={c?'true':undefined}><div className="compact-receipt-line"><span>{t(welchStatus(receipt.test_status))} · N={typeof receipt.eligible_rows==='number'?number(receipt.eligible_rows):'—'}{pairSummary?` · ${pairSummary}`:''}</span><details className="compact-receipt-details"><summary>{t('Analysis context')}</summary><p>{t('Independent group means; equal variances are not required. Group descriptives remain available when inference is unavailable.')}</p>{receipt.groups?.map((group,index)=><p key={index}>{JSON.stringify(group.label)} · n={number(group.n)}</p>)}{details}</details></div>{unavailableFamily}{receipt.test_status!=='computed'&&<strong>{t(welchStatus(receipt.test_status))}</strong>}{receipt.p_status==='underflow'&&<strong>{t('Numerical underflow')}</strong>}</div>;
}
export type WelchCheck={column:string;test_status?:string;group_summaries?:WelchGroup[]};
export function WelchPreflight({checks}:{checks:WelchCheck[]}){
 const groups=checks.filter(check=>check.test_status);if(!groups.length)return null;
 const unavailable=[...new Set(groups.filter(check=>check.test_status!=='computed').map(check=>t(welchStatus(check.test_status))))];
 const available=groups.filter(check=>check.test_status==='computed').length;
 return <div data-welch-preflight="true" role="note"><p>{t('Test availability')}: {available}/{groups.length} · {t('Group descriptives remain available')}</p>{unavailable.length>0&&<p>{unavailable.join(' · ')}</p>}<details><summary>{t('Per-column group scope')}</summary><Table translateHeaders columns={['Measured column','Test availability','Group observation counts']} rows={groups.map(check=>({'Measured column':check.column,'Test availability':t(welchStatus(check.test_status)),'Group observation counts':check.group_summaries?.map(group=>`${JSON.stringify(group.label)}: n=${group.n}`).join(' · ')||''}))}/></details></div>;
}
