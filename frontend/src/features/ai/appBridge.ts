import type {AgentProposal} from './agentContext';
/** Embedded preparation chats use the same app host and mutation refresh as the main chat. */
export function requestAppAction(proposal:AgentProposal):Promise<void>{
 return new Promise((resolve,reject)=>{if(window.dispatchEvent(new CustomEvent('prism-agent-app-action',{cancelable:true,detail:{proposal,resolve,reject}})))reject(new Error('Application host unavailable.'));});
}
export function refreshAppServices(operations:string[]):Promise<void>{
 return new Promise((resolve,reject)=>{if(window.dispatchEvent(new CustomEvent('prism-agent-service-changes',{cancelable:true,detail:{operations,resolve,reject}})))reject(new Error('Application host unavailable.'));});
}
