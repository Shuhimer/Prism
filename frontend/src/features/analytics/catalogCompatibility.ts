/** A newer server may publish methods the current frontend cannot configure yet. */
export function compatibleCategories<T extends {methods:readonly string[]}>(categories:readonly T[],known:readonly {method:string}[]):T[]{
 const supported=new Set(known.map(item=>item.method));
 return categories.map(category=>({...category,methods:category.methods.filter(method=>supported.has(method))})).filter(category=>category.methods.length>0) as T[];
}
