/** Stable additive selection: never reorder existing dimensions or exceed the analysis limit. */
export function addFeatures(selected: string[], candidates: string[], limit: number) {
  return [...new Set([...selected, ...candidates])].slice(0, Math.max(selected.length, limit));
}
export function removeFeatures(selected: string[], candidates: string[]) {
  const excluded = new Set(candidates);
  return selected.filter(name => !excluded.has(name));
}
