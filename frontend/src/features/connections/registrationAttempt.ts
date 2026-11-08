/** Retain successful side effects while a registration is retried in this editor. */
export class RegistrationAttempt {
 private signature='';
 private source='';
 private dataset='';
 private running=false;
 enter(signature:string){if(this.running)return false;this.running=true;if(this.signature!==signature){this.signature=signature;this.source='';this.dataset='';}return true;}
 leave(){this.running=false;}
 async sourceId(create:()=>Promise<string>){if(!this.source)this.source=await create();return this.source;}
 async datasetId(build:()=>Promise<string>){if(!this.dataset)this.dataset=await build();return this.dataset;}
}
