import {readFile} from 'node:fs/promises';

export const generatedAnalysisCatalog=JSON.parse(await readFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8'));
export const additionalMethodsLiteral=`const additionalMethods=${JSON.stringify(generatedAnalysisCatalog.additional_methods)};`;
export const additionalModuleInjection=source=>source.replace(/import \{additionalMethods\} from '\.\/features\/analytics\/additionalMethods';/,additionalMethodsLiteral);
export const injectAdditionalModule=source=>source.replace(/import \{(?:additionalMethods,additionalFamily|additionalFamily,additionalMethods)\} from '\.\/additionalMethods';/,`${additionalMethodsLiteral}\nconst additionalFamily=method=>additionalMethods[method]?.family;`)
 .replace("import {additionalIds} from './additionalMethods';",`${additionalMethodsLiteral}\nconst additionalIds=(...families)=>Object.entries(additionalMethods).filter(([,spec])=>families.includes(spec.family)).map(([id])=>id);`);
