import { t } from '../../i18n';
import type { ScreenContext } from './agentContext';

/** Local suggestions need no extra model request and never execute an action. */
export function suggestedPrompts(context: ScreenContext, options: { enabled: boolean; busy: boolean; readonly: boolean; hasImages: boolean; hasAnalysis: boolean; recentQuestions: string[] }): string[] {
  if (!options.enabled || options.busy) return [];
  const prompts: string[] = [];
  if (options.hasImages) prompts.push(t("첨부 이미지의 핵심 내용을 설명해 주세요."));
  if (options.hasAnalysis) prompts.push(t("방금 실행한 분석 결과와 해석할 때 주의할 점을 설명해 주세요."));
  if (context.dataset_id) {
    if (context.filters?.length) prompts.push(t("현재 필터 범위의 주요 통계와 전체 데이터의 차이를 설명해 주세요."));
    if(context.page==='preparation'){
      prompts.push(t("메타데이터를 확인하고 결측값·자료형·이상값을 정리할 GUI 전처리 설정을 제안해 주세요."));
      if(!options.readonly)prompts.push(t("현재 워크플로우에 필요한 pandas 또는 Polars 전처리 Python 코드를 생성해 주세요."),t("동일 DB 소스인지 확인하고 필터·집계·Join을 DB에서 처리할 SQL 튜닝안을 제안해 주세요."));
    } else if (context.widget_id || context.page === 'builder') {
      prompts.push(t("이 차트의 설정과 데이터 특성을 바탕으로 해석 시 주의할 점을 설명해 주세요."));
      if (!options.readonly) prompts.push(t("이 차트에 더 적합한 차트 유형과 축 설정을 제안해 주세요."));
    } else if (context.page === 'statistics' || context.page === 'mining') {
      prompts.push(context.page === 'mining' ? t("이 데이터에 적합한 마이닝 방법과 사용할 컬럼을 추천해 주세요.") : t("이 데이터에 적합한 통계 분석 방법과 사용할 컬럼을 추천해 주세요."));
    } else {
      prompts.push(t("이 데이터의 주요 컬럼와 결측값 등 데이터 품질을 확인해 주세요."));
      if (!options.readonly) prompts.push(t("이 데이터에 적합한 차트와 축을 추천해 주세요."));
    }
    if (!options.readonly) prompts.push(t("이 데이터로 핵심 지표를 살펴볼 수 있는 대시보드를 제안해 주세요."));
  }
  return [...new Set(prompts)].filter(prompt => !options.recentQuestions.includes(prompt)).slice(0, 3);
}
