/** Component-scoped bounded cache; hidden columns never start new work. */
export type DistributionEntry<T> = {value:T;error?:never}|{error:true;value?:never};
export class DistributionPool<T> {
  private values = new Map<string,DistributionEntry<T>>();
  private active = new Map<string,AbortController>();
  private wanted:string[]=[];
  private disposed=false;
  private timer:ReturnType<typeof setTimeout>|undefined;
  constructor(private load:(key:string,signal:AbortSignal)=>Promise<T>,private changed:()=>void,private concurrency=3,private capacity=80,private delay=80){}
  get(key:string){return this.values.get(key);}
  get size(){return this.values.size;}
  setWanted(keys:string[]){
    if(this.disposed)return;
    this.wanted=[...new Set(keys)].slice(0,this.capacity);
    for(const [key,controller] of this.active)if(!this.wanted.includes(key)){controller.abort();this.active.delete(key);}
    for(const key of this.wanted){const value=this.values.get(key);if(value){this.values.delete(key);this.values.set(key,value);}}
    this.trim();clearTimeout(this.timer);this.timer=setTimeout(()=>this.pump(),this.delay);
  }
  retry(key:string){this.values.delete(key);this.setWanted(this.wanted);this.changed();}
  dispose(){this.disposed=true;clearTimeout(this.timer);for(const controller of this.active.values())controller.abort();this.active.clear();this.values.clear();}
  private trim(){for(const key of this.values.keys()){if(this.values.size<=this.capacity)break;if(!this.wanted.includes(key))this.values.delete(key);}}
  private pump(){
    if(this.disposed)return;
    for(const key of this.wanted){
      if(this.active.size>=this.concurrency)break;
      if(this.active.has(key)||this.values.has(key))continue;
      const controller=new AbortController();this.active.set(key,controller);
      Promise.resolve().then(()=>this.load(key,controller.signal)).then(value=>{
        if(!this.disposed&&!controller.signal.aborted)this.values.set(key,{value});
      },()=>{if(!this.disposed&&!controller.signal.aborted)this.values.set(key,{error:true});}).finally(()=>{
        if(this.active.get(key)===controller)this.active.delete(key);
        if(!this.disposed){this.trim();this.changed();this.pump();}
      });
    }
  }
}
