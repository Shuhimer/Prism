import {useCallback,useEffect,useRef} from 'react';
/** Reset the work surface after an intentional route change, without taking chat focus. */
export function useWorkspaceScrollReset(){
 const pending=useRef<number|null>(null);
 useEffect(()=>()=>{if(pending.current!==null)cancelAnimationFrame(pending.current);},[]);
 return useCallback(()=>{
  if(pending.current!==null)cancelAnimationFrame(pending.current);
  pending.current=requestAnimationFrame(()=>{pending.current=null;window.scrollTo({top:0,left:0,behavior:'instant'});});
 },[]);
}
