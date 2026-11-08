import {useEffect,useId,useRef,useState} from 'react';
import {t,tx} from '../../i18n';
/** Keep partial keyboard input while preflight validates the current numeric value. */
export function NumericParameter({label,value,min,max,step=1,onChange}:{label:string;value:number;min:number;max:number;step?:number|'any';onChange:(value:number)=>void}){
 const focused=useRef(false),id=useId();
 const [draft,setDraft]=useState(Number.isFinite(value)?String(value):'');
 const [blurred,setBlurred]=useState(false);
 useEffect(()=>{if(!focused.current)setDraft(Number.isFinite(value)?String(value):'');},[value]);
 const invalid=!Number.isFinite(value)||value<min||value>max||(step!=='any'&&Math.abs((value-min)/step-Math.round((value-min)/step))>1e-7);
 return <label className="field"><span>{t(label)}</span><input aria-label={t(label)} type="number" value={draft} min={min} max={max} step={step} aria-invalid={invalid} aria-describedby={blurred&&invalid?id:undefined} onFocus={()=>{focused.current=true;setBlurred(false);}} onBlur={()=>{focused.current=false;setBlurred(true);setDraft(Number.isFinite(value)?String(value):'');}} onChange={event=>{setDraft(event.target.value);onChange(event.target.value.trim()===''?Number.NaN:Number(event.target.value));}}/>{blurred&&invalid&&<small id={id} role="status">{!Number.isFinite(value)?t('Enter a valid number.'):tx('Enter a value between {0} and {1}.',[min,max])}</small>}</label>;
}
