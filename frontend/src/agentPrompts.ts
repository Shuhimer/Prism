import type { ScreenContext } from './agentContext';

/** Local suggestions need no extra model request and never execute an action. */
export function suggestedPrompts(context: ScreenContext, options: { enabled: boolean; busy: boolean; readonly: boolean; hasImages: boolean; hasAnalysis: boolean; recentQuestions: string[] }): string[] {
  if (!options.enabled || options.busy) return [];
  const prompts: string[] = [];
  if (options.hasImages) prompts.push('첨부 이미지의 핵심 내용을 설명해 주세요.');
  if (options.hasAnalysis) prompts.push('방금 실행한 분석 결과와 해석할 때 주의할 점을 설명해 주세요.');
  if (context.dataset_id) {
    if (context.filters?.length) prompts.push('현재 필터 범위의 주요 통계와 전체 데이터의 차이를 설명해 주세요.');
    if (context.widget_id || context.page === 'builder') {
      prompts.push('이 차트의 설정과 데이터 특성을 바탕으로 해석 시 주의할 점을 설명해 주세요.');
      if (!options.readonly) prompts.push('이 차트에 더 적합한 차트 유형과 축 설정을 제안해 주세요.');
    } else if (context.page === 'statistics' || context.page === 'mining') {
      prompts.push(context.page === 'mining' ? '이 데이터에 적합한 마이닝 방법과 사용할 피쳐를 추천해 주세요.' : '이 데이터에 적합한 통계 분석 방법과 사용할 피쳐를 추천해 주세요.');
    } else {
      prompts.push('이 데이터의 주요 피쳐와 결측값 등 데이터 품질을 확인해 주세요.');
      if (!options.readonly) prompts.push('이 데이터에 적합한 차트와 축을 추천해 주세요.');
    }
    if (!options.readonly) prompts.push('이 데이터로 핵심 지표를 살펴볼 수 있는 대시보드를 제안해 주세요.');
  }
  return [...new Set(prompts)].filter(prompt => !options.recentQuestions.includes(prompt)).slice(0, 3);
}
