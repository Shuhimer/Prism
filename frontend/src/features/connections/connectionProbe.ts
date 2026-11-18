export async function connectionProbe(submit:()=>Promise<unknown>):Promise<string>{
 // api() waits for asynchronous connection tests and unwraps job.result.value.
 const value=await submit();
 if(!value||typeof value!=='object'||!('ok' in value)||value.ok!==true||!('scope' in value)||typeof value.scope!=='string'||!value.scope.trim())throw new Error('Connection test returned an invalid result. Test the connection again.');
 return value.scope;
}
