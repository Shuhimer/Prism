/** Shared scalar-column compatibility check; inference still validates server-side. */
export function modelInputIssues(features:readonly string[],columns:readonly {name:string;numeric:boolean}[]){
 const available=new Map(columns.map(column=>[column.name,column.numeric]));
 return {missing:features.filter(name=>!available.has(name)),nonnumeric:features.filter(name=>available.has(name)&&!available.get(name))};
}
