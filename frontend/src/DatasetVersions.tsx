import { createContext, useContext } from 'react';

export const DatasetVersions = createContext<Record<string, string>>({});
export const useDatasetVersion = (id: string) => useContext(DatasetVersions)[id] || id;
