/** Resolve translated labels at invocation time; option calculation stays pure. */
import { t } from '../../i18n';
import { chartOption as buildOptions } from './chartOptions';

export function chartOption(config: Parameters<typeof buildOptions>[0], payload: Parameters<typeof buildOptions>[1], interactive = false, compact = false) {
  if(payload.change_points!==undefined)payload={...payload,x_label:t(payload.x_label||'Observation step')};
  return buildOptions(config, payload, interactive, compact, { size: t("크기"), outliers: t("이상치") });
}
