import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import ts from "@typescript/typescript6";

const source = await readFile(
  new URL("../../src/features/charts/chartDraft.ts", import.meta.url),
  "utf8",
);
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText;
const { chartDraftKey } = await import(
  "data:text/javascript;base64," + Buffer.from(compiled).toString("base64")
);

const chart = { kind: "bar", x: "region", y: "sales", title: "Sales" };
const draft = {
  datasetId: "dataset",
  config: chart,
  selection: null,
  editing: null,
};
const key = (changes = {}, charts = null) =>
  chartDraftKey({ ...draft, ...changes }, charts);

test("chart draft identity covers the dataset, target and meaningful settings", () => {
  assert.notEqual(key({ datasetId: "another" }), key());
  assert.notEqual(key({ editing: "widget" }), key());
  assert.notEqual(
    key({
      config: {
        ...chart,
        cross_filters: [{ column: "region", operator: "in", values: ["East"] }],
      },
    }),
    key(),
  );
  assert.notEqual(key({ config: { ...chart, title: "Updated title" } }), key());
  assert.equal(
    key({ config: { title: "Sales", y: "sales", x: "region", kind: "bar" } }),
    key(),
  );
  const restored = { ...chart, title: "Updated title" };
  restored.title = "Sales";
  assert.equal(key({ config: restored }), key());
});

test("chart draft identity covers ordered multi-Y charts and ignores the focused card", () => {
  const charts = [chart, { ...chart, y: "profit", title: "Profit" }];
  const selection = { scope: "dataset", names: [], charts, active_index: 0 };
  assert.equal(
    key({ selection }, charts),
    key({ selection: { ...selection, active_index: 1 } }, charts),
  );
  assert.notEqual(
    key({ selection }, charts),
    key({ selection }, [...charts].reverse()),
  );
  assert.notEqual(key({ selection }, charts), key({ selection }, [chart]));
  assert.notEqual(key({ selection }, []), key());
});
