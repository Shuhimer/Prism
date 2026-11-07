/** Quote administrator-listed schema/table identifiers without changing case. */
export function tableReference(table:string,kind:string):string{
 const quote=(name:string)=>kind==='mysql'||kind==='mariadb'||kind==='clickhouse'?`\`${name.replaceAll('`','``')}\``:kind==='sqlserver'?`[${name.replaceAll(']',']]')}]`:`"${name.replaceAll('"','""')}"`;
 return table.split('.').map(quote).join('.');
}
