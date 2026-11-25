import catalog from './analysisCatalog.generated.json';
import type {AnalysisMethod} from '../../types';
export type AlgorithmControl={label:string;type:string;default:number|string|boolean;minimum?:number;maximum?:number;choices?:string[];when?:Record<string,(number|string|boolean)[]>};
export type AdditionalSpec={label:string;label_ko:string;description:string;family:string;category:string;minimum_features:number;maximum_features:number|null;shared_cohort_maximum_features?:number;minimum_rows:number;max_rows:number;controls:Record<string,AlgorithmControl>};
export const additionalMethods:Partial<Record<AnalysisMethod,AdditionalSpec>>=catalog.additional_methods;
export const additionalFamily=(method:AnalysisMethod)=>additionalMethods[method]?.family;
export const additionalIds=(...families:string[])=>Object.entries(additionalMethods).filter(([,spec])=>families.includes(spec!.family)).map(([id])=>id);
