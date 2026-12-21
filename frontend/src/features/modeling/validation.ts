import type { Dataset } from "../../types";
type Profile = Pick<Dataset, "id" | "rows" | "columns">;
export type ModelingFilter = {
  column: string;
  operator: "in" | "range";
  values: string;
  lower: string;
  upper: string;
};
export type ModelingInput = {
  tab: string;
  name: string;
  sourceId: string;
  rightId: string;
  left: Profile | null;
  right: Profile | null;
  keys: { left: string; right: string }[];
  rowKeys: string[];
  pivotColumn: string;
  measure: string;
  aggregation: string;
  pivotValues: string;
  filters: ModelingFilter[];
};
const numericJoinFamily = (dtype: string) => {
  const value = (dtype || "").toUpperCase().replaceAll(" ", "");
  return /^(DECIMAL|NUMERIC|NUMBER)/.test(value)
    ? value
    : /^(FLOAT|DOUBLE|REAL)/.test(value)
      ? "float"
      : "integer";
};
const lines = (text: string) =>
  text
    .split("\n")
    .map((value) => value.trim())
    .filter(Boolean);
export function modelingProblem(input: ModelingInput) {
  if (!input.name.trim() || input.name.length > 120)
    return "Enter a dataset name of up to 120 characters.";
  if (!["join", "pivot"].includes(input.tab)) return "";
  if (!input.left || input.left.id !== input.sourceId)
    return "Wait for the source dataset columns to load.";
  const columns = new Map(
    input.left.columns.map((column) => [column.name, column]),
  );
  if (input.tab === "join") {
    if (!input.right || input.right.id !== input.rightId)
      return "Choose both datasets and wait for their columns.";
    if (
      !input.keys.length ||
      input.keys.length > 8 ||
      input.keys.some(
        (key) =>
          !columns.has(key.left) ||
          !input.right!.columns.some((column) => column.name === key.right),
      )
    )
      return "Choose valid columns for every join key.";
    if (
      new Set(input.keys.map((key) => key.left)).size !== input.keys.length ||
      new Set(input.keys.map((key) => key.right)).size !== input.keys.length
    )
      return "Join keys must not repeat a column.";
    for (const key of input.keys) {
      const a = columns.get(key.left)!,
        b = input.right.columns.find((column) => column.name === key.right)!;
      if (
        (a.numeric !== b.numeric ||
          (a.numeric &&
            b.numeric &&
            numericJoinFamily(a.dtype) !== numericJoinFamily(b.dtype))) &&
        a.missing < input.left.rows &&
        b.missing < input.right.rows
      )
        return "Join key types are incompatible. Prepare matching column types first.";
    }
    return "";
  }
  if (
    !input.rowKeys.length ||
    input.rowKeys.length > 8 ||
    new Set(input.rowKeys).size !== input.rowKeys.length ||
    input.rowKeys.some((key) => !columns.has(key) || key === input.pivotColumn)
  )
    return "Choose 1–8 distinct row columns, separate from the pivot column.";
  if (!columns.has(input.pivotColumn) || !columns.has(input.measure))
    return "Choose the pivot column and measure.";
  if (input.aggregation !== "count" && !columns.get(input.measure)!.numeric)
    return "Choose a numeric measure for this aggregation.";
  const values = [...new Set(lines(input.pivotValues))];
  if (
    values.length > 50 ||
    values.some((value) => input.rowKeys.includes(value))
  )
    return "Use up to 50 pivot values without row-column name collisions.";
  for (const filter of input.filters) {
    if (!columns.has(filter.column)) return "Choose a valid filter column.";
    if (filter.operator === "in") {
      const values = lines(filter.values);
      if (!values.length || values.length > 200)
        return "Enter 1–200 filter values, one per line.";
    } else {
      const lower =
          filter.lower.trim() === "" ? undefined : Number(filter.lower),
        upper = filter.upper.trim() === "" ? undefined : Number(filter.upper);
      if (
        !columns.get(filter.column)!.numeric ||
        (lower === undefined && upper === undefined) ||
        (lower !== undefined && !Number.isFinite(lower)) ||
        (upper !== undefined && !Number.isFinite(upper)) ||
        (lower !== undefined && upper !== undefined && lower > upper)
      )
        return "Enter a valid numeric filter range, with lower bound at most upper bound.";
    }
  }
  return "";
}
