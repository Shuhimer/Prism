// Bounded, tab-local diagnostics. Never record IDs, query values, tokens or bodies.
export type Measurement={phase:string;milliseconds:number;at:string};
const recent:Measurement[]=[];
export function recordMeasurement(phase:string,milliseconds:number){if(!Number.isFinite(milliseconds)||milliseconds<0)return;recent.push({phase,milliseconds:Math.round(milliseconds*100)/100,at:new Date().toISOString()});if(recent.length>200)recent.splice(0,recent.length-200);}
export const readMeasurements=()=>recent.slice();
