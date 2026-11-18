import type { DatasetInfo } from '../../types';
/** Missing provenance never grants source mutation controls. */
export function isManagedOriginal(dataset?: DatasetInfo): boolean {
  return dataset?.classification === 'source';
}
export function matchingDatasets(datasets: DatasetInfo[], search: string, classification: string) {
  const query = search.trim().toLocaleLowerCase();
  return datasets.filter(item => (classification === 'all' || (item.classification || 'unknown') === classification)
    && (!query || item.name.toLocaleLowerCase().includes(query) || item.id.toLocaleLowerCase().includes(query)));
}
export const managementPageSize = 25;

export function sortManagementDatasets(datasets: DatasetInfo[], sort: 'name' | 'newest') {
  return [...datasets].sort((a, b) => sort === 'name' ? a.name.localeCompare(b.name) || a.id.localeCompare(b.id) : b.created_at.localeCompare(a.created_at) || a.name.localeCompare(b.name));
}

/** A failed first extraction has a registration but no selectable dataset. */
export function unpublishedSources<T extends { id: string }>(sources: T[], datasets: DatasetInfo[]): T[] {
  const published = new Set(datasets.map(item => item.managed_source?.id).filter(Boolean));
  return sources.filter(item => !published.has(item.id));
}

/** Catalog metadata is authoritative; names and file extensions are never provenance. */
export function datasetOriginKind(dataset: DatasetInfo): string {
  if (dataset.managed_source?.source_kind === 'preparation') return 'preparation';
  if (dataset.classification === 'derived') return dataset.lineage?.operation || 'derived';
  return dataset.managed_source?.source_kind || (dataset.classification === 'source' ? 'source' : 'unknown');
}
