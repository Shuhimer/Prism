import {createContext,useContext,useEffect,useId,useRef} from 'react';

export type SettingsDraft={dirty:boolean;busy?:boolean;discard:()=>void};
export type DraftRegistration=(id:string,draft:SettingsDraft|null)=>void;
export const SettingsDraftContext=createContext<DraftRegistration|null>(null);

/** Child settings report unsaved edits and pending writes to the enclosing dialog. */
export function useSettingsDraft(draft:SettingsDraft){
  const register=useContext(SettingsDraftContext),id=useId(),latest=useRef(draft.discard);
  latest.current=draft.discard;
  useEffect(()=>{register?.(id,{dirty:draft.dirty,busy:!!draft.busy,discard:()=>latest.current()});},[register,id,draft.dirty,draft.busy]);
  useEffect(()=>()=>{register?.(id,null);},[register,id]);
}
