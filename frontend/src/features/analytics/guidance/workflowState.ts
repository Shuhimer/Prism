/** Input validation checks executability; it cannot verify the study design. */
export function workflowStage({busy,hasResult,checking,valid}:{busy:boolean;hasResult:boolean;checking:boolean;valid:boolean}):'configure'|'run'|'read'{
  if(hasResult)return 'read';
  return busy||(!checking&&valid)?'run':'configure';
}
