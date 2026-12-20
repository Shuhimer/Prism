import { readFileSync, readdirSync } from "node:fs";

const localeDir = new URL("../frontend/src/locales/", import.meta.url);
const catalogs = Object.fromEntries(
  readdirSync(localeDir)
    .filter((name) => name.endsWith(".json"))
    .sort()
    .map((name) => [
      name.slice(0, -5),
      JSON.parse(readFileSync(new URL(name, localeDir), "utf8")),
    ]),
);

function repeatedLabels(messages, language) {
  const groups = new Map();
  for (const [key, value] of Object.entries(messages)) {
    const normalized = value
      .normalize("NFKC")
      .trim()
      .replace(/\s+/gu, " ")
      .toLocaleLowerCase(language);
    const keys = groups.get(normalized) ?? [];
    keys.push(key);
    groups.set(normalized, keys);
  }
  return [...groups.entries()]
    .filter(([, keys]) => keys.length > 1)
    .map(([label, keys]) => ({ label, keys: keys.sort() }));
}

const byLocale = Object.fromEntries(
  Object.entries(catalogs).map(([language, messages]) => [
    language,
    repeatedLabels(messages, language),
  ]),
);
const englishCandidates = byLocale.en.map((group) => ({
  ...group,
  exactMatchingLocales: Object.keys(catalogs).filter((language) =>
    group.keys.every(
      (key) => Object.hasOwn(catalogs[language], key) &&
        catalogs[language][key] === catalogs[language][group.keys[0]],
    ),
  ),
  matchingLocales: Object.keys(catalogs).filter((language) =>
    byLocale[language].some((entry) =>
      group.keys.every((key) => entry.keys.includes(key)),
    ),
  ),
}));
if (process.argv.includes("--summary")) {
  for (const [language, groups] of Object.entries(byLocale))
    console.log(`${language} ${groups.length}`);
  console.log(
    `English groups with matching labels in every locale ${englishCandidates.filter((group) => group.matchingLocales.length === Object.keys(catalogs).length).length}`,
  );
  console.log(
    `English groups with exact labels in every locale ${englishCandidates.filter((group) => group.exactMatchingLocales.length === Object.keys(catalogs).length).length}`,
  );
} else {
  console.log(JSON.stringify({ englishCandidates, byLocale }, null, 2));
}
