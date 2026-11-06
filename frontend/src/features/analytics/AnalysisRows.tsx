import {number} from '../../api';
import {t} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {analysisRowCounts} from './rowCounts';
export function AnalysisRows({result}:{result:AnalysisResult}){
 const counts=analysisRowCounts(result,number,t('Unknown'));
 return <div className="analysis-meta">
  <span><b>{number(result.source_rows)}</b> {t('전체 행')}</span>
  <span><b>{counts.used}</b> {t(counts.perColumn?'Rows used per successful column':'사용 행')}</span>
  <span><b>{counts.excluded}</b> {t(counts.perColumn?'Rows excluded per successful column':'제외 행')}</span>
 </div>;
}
