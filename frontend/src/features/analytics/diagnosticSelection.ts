import type {AnalysisResult,DiagnosticKey,Widget} from '../../types';
export const diagnosticKeys=['reliability','precision_recall','roc','residual_vs_fitted','residual_distribution','residual_qq'] as const;
export const diagnosticNames:Record<DiagnosticKey,string>={reliability:'Probability reliability',precision_recall:'Precision–recall',roc:'ROC curve',residual_vs_fitted:'Residual versus fitted',residual_distribution:'Residual distribution',residual_qq:'Residual Q–Q'};
/** Pure immutable selection. Public responses may already contain one resolved artifact. */
export function selectDiagnostic(result:AnalysisResult|undefined|null,key:string|undefined):{result:AnalysisResult|null;error:string|null}{
 if(!result)return {result:null,error:null};
 key=key||result.diagnostic_key;
 if(!key)return {result,error:null};
 if(!diagnosticKeys.includes(key as DiagnosticKey))return {result:null,error:'Unknown diagnostic selection.'};
 if(result.diagnostic_key){return result.diagnostic_key===key?{result:{...result,diagnostic_receipt:result.diagnostic_receipt||result.receipt||{},plot:result.plot?{...result.plot,diagnostic_key:key as DiagnosticKey,diagnostic_receipt:result.diagnostic_receipt||result.receipt||{}}:null},error:null}:{result:null,error:'The selected diagnostic is not present in this saved artifact.'};}
 const component=result.diagnostics?.[key as DiagnosticKey];
 if(!component)return {result:null,error:'This diagnostic was not recorded for the saved run. No model was refitted.'};
 if(component.status!=='available')return {result:null,error:component.reason||'This diagnostic is unavailable for the saved run.'};
 return {result:{...result,diagnostic_key:key as DiagnosticKey,diagnostic_receipt:component.receipt||{},metrics:component.metrics||[],tables:component.tables||[],plot:component.plot?{...component.plot,diagnostic_key:key as DiagnosticKey,diagnostic_receipt:component.receipt||{}}:null,evaluation:component.evaluation||result.evaluation,notes:component.notes||[]},error:null};
}

/** Shared GET results are projection-specific; private GET contains the complete saved run. */
export function analysisProjectionIdentity(widget:Pick<Widget,'id'|'runId'|'sharedBoardId'|'diagnosticKey'|'view'|'tableIndex'|'columnIndex'>){return JSON.stringify(widget.sharedBoardId?[widget.sharedBoardId,widget.id,widget.runId,widget.diagnosticKey||null,widget.view||'summary',widget.tableIndex??0,widget.columnIndex??null]:[null,widget.id,widget.runId]);}
