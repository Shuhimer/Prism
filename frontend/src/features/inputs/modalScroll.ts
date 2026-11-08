// Reference counts belong to the document: dialogs may also live in a second window.
const documents=new WeakMap<Document,{locks:number;restore:()=>void}>();
export function lockModalScroll(owner:Document=document) {
 let state=documents.get(owner);
 if(!state){
  const root=owner.documentElement,value=root.style.getPropertyValue('overflow'),priority=root.style.getPropertyPriority('overflow');
  root.style.setProperty('overflow','hidden');
  state={locks:0,restore:()=>{if(value)root.style.setProperty('overflow',value,priority);else root.style.removeProperty('overflow');}};
  documents.set(owner,state);
 }
 const active=state;active.locks++;
 let released=false;
 return()=>{if(released)return;released=true;if(--active.locks===0){active.restore();documents.delete(owner);}};
}
