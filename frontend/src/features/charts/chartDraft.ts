import type { ChartConfig } from "../../types";
import type { BuilderSelection } from "./batchCharts";

export type ChartDraft = {
  datasetId: string;
  config: ChartConfig;
  selection: BuilderSelection | null;
  editing: string | null;
};

export function chartSettingsKey(charts: ChartConfig[]) {
  return JSON.stringify(
    charts.map((chart) =>
      chart.auto_title ? { ...chart, title: undefined } : chart,
    ),
    (_key, value) =>
      value && typeof value === "object" && !Array.isArray(value)
        ? Object.fromEntries(
            Object.keys(value)
              .sort()
              .map((key) => [key, value[key]]),
          )
        : value,
  );
}

export function chartDraftKey(draft: ChartDraft, charts: ChartConfig[] | null) {
  return JSON.stringify([
    draft.datasetId,
    draft.editing,
    charts === null,
    chartSettingsKey(charts ?? [draft.config]),
  ]);
}
