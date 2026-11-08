import {useEffect,useRef,useState} from 'react';

/** Serialize user mutations independently of background loading/polling. */
export function useExclusiveAction(){
  const locked=useRef(false),alive=useRef(true);
  const [pending,setPending]=useState(false);
  useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
  async function run(action:()=>Promise<void>){
    if(locked.current)return;
    locked.current=true;setPending(true);
    try{await action();}finally{locked.current=false;if(alive.current)setPending(false);}
  }
  return {pending,run};
}
