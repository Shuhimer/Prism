/** Controls that define the requested result or feasible system stay in the main form. */
export function primaryControlKeys(spec:{family:string;controls:Record<string,unknown>}):ReadonlySet<string>{
 const keys=spec.family==='forecast'?['horizon','period']:spec.family==='optimization'?['direction','lower_bound','use_upper_bound','upper_bound']:spec.family==='feature_selection'?['predictor_scope']:[];
 return new Set(keys.filter(key=>key in spec.controls));
}
