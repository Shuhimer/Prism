import {createContext,useEffect,useMemo,useState} from 'react';
import {api,post} from '../../api';
import type {AnalysisConfig,Dataset} from '../../types';
import type {AnalysisAvailability} from './analysisAvailability';
import {analysisDatasetToken,hasIncompleteNumbers} from './numericValidity';
import {analysisPayload} from './categoricalInputs';

export const AnalysisAvailabilityContext=createContext<AnalysisAvailability|null>(null);

/** One lightweight metadata request per settled configuration; never start a profile scan. */
export function useAnalysisAvailability(dataset:Dataset|null,config:AnalysisConfig|null):AnalysisAvailability|null {
  const source=useMemo(()=>JSON.stringify([analysisDatasetToken(dataset),dataset?.summary]),[dataset]);
  const configuration=useMemo(()=>JSON.stringify(config&&!hasIncompleteNumbers(config)?analysisPayload(config):config?{method:config.method,features:config.features}:null),[config]);
  const [cached,setCached]=useState<{source:string;configuration:string;value:AnalysisAvailability}|null>(null);
  useEffect(()=>{
    if(!dataset)return;
    const controller=new AbortController();
    const timer=setTimeout(()=>{
      api<AnalysisAvailability>(`/datasets/${encodeURIComponent(dataset.id)}/analysis/availability`,{...post({config:JSON.parse(configuration)}),signal:controller.signal})
        .then(value=>{if(!controller.signal.aborted)setCached({source,configuration,value});}).catch(()=>{/* The existing preflight remains authoritative if metadata is unavailable. */});
    },150);
    return()=>{clearTimeout(timer);controller.abort();};
  },[dataset?.id,source,configuration]);
  if(!dataset||cached?.source!==source)return null;
  return cached.configuration===configuration?cached.value:{...cached.value,roles:{},config_issues:[]};
}
