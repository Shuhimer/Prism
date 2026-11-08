import type {ReactNode} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {AnalysisResult,WelchGroup} from '../../types';
import {welchStatus} from './welchPresentation';
export function WelchReceipt({result,context}:{result:AnalysisResult;context?:ReactNode}){
 const receipt=result.welch_test,family=result.multiple_testing;if(result.method!=='welch_anova')return null;
 const familyLabel=family?<span>{t('Holm family: available / requested')}: {family.available_p_values}/{family.family_size}{family.status==='no_available_p_values'?` · ${t('No available p-values')}`:''}</span>:null;
 if(!receipt)return familyLabel;
 return <div className="analysis-compact-receipt" role="note" data-welch-receipt="true"><div className="compact-receipt-line"><span>{t(welchStatus(receipt.test_status))} · {t('Valid rows')}: {typeof receipt.eligible_rows==='number'?number(receipt.eligible_rows):'—'}</span><details className="compact-receipt-details"><summary>{t('분석 참고')}</summary><p>{t('Independent group means; equal variances are not required. Group descriptives remain available when inference is unavailable.')}</p>{receipt.groups?.map((group,index)=><p key={index}>{JSON.stringify(group.label)} · n={number(group.n)}</p>)}{context}</details></div>{familyLabel}{receipt.test_status!=='computed'&&<strong>{t(welchStatus(receipt.test_status))}</strong>}{receipt.p_status==='underflow'&&<strong>{t('Numerical underflow')}</strong>}</div>;
}
export type WelchCheck={column:string;test_status?:string;group_summaries?:WelchGroup[]};
export function WelchPreflight({checks}:{checks:WelchCheck[]}){
 const groups=checks.filter(check=>check.test_status);if(!groups.length)return null;
 const unavailable=[...new Set(groups.filter(check=>check.test_status!=='computed').map(check=>t(welchStatus(check.test_status))))];
 const available=groups.filter(check=>check.test_status==='computed').length;
 return <div data-welch-preflight="true" role="note"><p>{t('Test availability')}: {available}/{groups.length} · {t('Group descriptives remain available')}</p>{unavailable.length>0&&<p>{unavailable.join(' · ')}</p>}<details><summary>{t('Per-column group scope')}</summary><Table translateHeaders columns={['Measured column','Test availability','Group observation counts']} rows={groups.map(check=>({'Measured column':check.column,'Test availability':t(welchStatus(check.test_status)),'Group observation counts':check.group_summaries?.map(group=>`${JSON.stringify(group.label)}: n=${group.n}`).join(' · ')||''}))}/></details></div>;
}
