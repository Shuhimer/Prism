import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import ts from "@typescript/typescript6";
import { resolveI18n } from "../i18n-loader.mjs";

const source = readFileSync(
  new URL("../../src/preferences.ts", import.meta.url),
  "utf8",
).replace(/import \{ pageNames.*\n/, "const pageNames={};\n");
const code = ts.transpileModule(resolveI18n(source), {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText;
const { markPendingTheme, clearPendingTheme, withPendingTheme } = await import(
  "data:text/javascript;base64," + Buffer.from(code).toString("base64")
);

const profile = (subject = "a", theme = "system") => ({
  workspace: "w",
  subject,
  preferences: { theme },
});
const themeAfterLoad = (value) => withPendingTheme(value).preferences.theme;

test.beforeEach(() => {
  const values = new Map();
  globalThis.localStorage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: (key) => values.delete(key),
  };
});

test("an unconfirmed theme wins over the older server profile until it is saved", () => {
  markPendingTheme("light", profile());
  assert.equal(themeAfterLoad(profile()), "light");
  clearPendingTheme("light");
  assert.equal(themeAfterLoad(profile()), "system");
});

test("confirming an earlier save keeps a newer choice", () => {
  markPendingTheme("light", profile());
  markPendingTheme("dark", profile());
  clearPendingTheme("light");
  assert.equal(themeAfterLoad(profile()), "dark");
});

test("a pending theme never applies to another account", () => {
  markPendingTheme("light", profile("a"));
  assert.equal(themeAfterLoad(profile("b", "dark")), "dark");
});

test("a choice made before the profile loads is kept", () => {
  markPendingTheme("light", null);
  assert.equal(themeAfterLoad(profile()), "light");
});

test("expired, invalid and unavailable storage falls back to the server", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: 1_000_000 });
  markPendingTheme("light", profile());
  t.mock.timers.tick(5 * 60 * 1000);
  assert.equal(themeAfterLoad(profile()), "system");
  localStorage.setItem("prism.theme.pending.v1", "{broken");
  assert.equal(themeAfterLoad(profile()), "system");
  globalThis.localStorage = {
    getItem() {
      throw new Error("denied");
    },
    setItem() {
      throw new Error("denied");
    },
  };
  markPendingTheme("light", profile());
  assert.equal(themeAfterLoad(profile()), "system");
});
