import {HelpTip} from '../inputs/HelpTip';
import {ScopeReceipt} from './ScopeReceipt';
import {number} from '../../api';
import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {analysisRowCounts,pairwiseRowRange} from './rowCounts';
export function AnalysisRows({result}:{result:AnalysisResult}){
 const counts=analysisRowCounts(result,number,t('Unknown'));
 return <div className="analysis-meta">
  <span><b>{number(result.source_rows)}</b> {t('전체 행')}</span>
  {result.method==='correlation'?<span><b>{pairwiseRowRange(result,number,t('Unknown'))}</b> {t('Pairwise observation counts')}</span>:!(result.method==='mutual_information'&&result.automatic_selection?.strategy==='per_column')&&<>
  <span><b>{counts.used}</b> {t(counts.perColumn?'Rows used per successful column':'사용 행')}</span>
  <span><b>{counts.excluded}</b> {t(counts.perColumn?'Rows excluded per successful column':'제외 행')}</span>
  </>}
  {result.method==='correlation'&&<HelpTip label={t('Pairwise observation counts')}>{t('Overall rows describe the analysis scope. Check the pairwise observation counts table for each coefficient.')}</HelpTip>}
  <ScopeReceipt compact value={result.automatic_selection}/>
  {result.distribution_diagnostic?.constant_or_singleton===true&&<span role="note">{t('No observed variation')}</span>}
  {result.analysis_window&&<span>{t('Analyzed order range')}: <b>{result.analysis_window.first_order_key}</b> → <b>{result.analysis_window.last_order_key}</b></span>}
 </div>;
}
