import type {AnalysisMethod, Dataset} from '../../../types';
import type {ExplorationFocus} from '../../ai/agentContext';
import type {GuideAnswers} from './guideGraph';

type Purpose = {label:string; answers:GuideAnswers; method?:never} | {label:string; method:AnalysisMethod; answers?:never};

// Only pre-answer the purpose expressed by the button. Sample design and column roles belong to the user.
const describe:Purpose={label:'Understand my data',answers:{goal:'describe'}};
const shape:Purpose={label:'Distribution shape and normality',answers:{goal:'diagnostics',reference_question:'normality'}};
const model:Purpose={label:'Explain or predict an outcome',answers:{goal:'modeling'}};

export const categoryPurposes: Record<string,readonly Purpose[]> = {
  descriptive: [describe,shape],
  relationships: [{label:'Explore relationships',answers:{goal:'association'}}],
  testing: [
    {label:'Compare groups or a reference',answers:{goal:'compare'}},
    {label:'Check a distribution or a reference',answers:{goal:'diagnostics'}},
  ],
  prediction: [model],
  classification: [model],
  temporal: [
    {label:'Trend and seasonal patterns',answers:{goal:'time',time_goal:'pattern'}},
    {label:'Forecast later observations',answers:{goal:'time',time_goal:'forecast'}},
  ],
  clustering: [{label:'Groups of similar observations',answers:{goal:'structure',structure_goal:'clusters'}}],
  anomalies: [
    {label:'Unusual observations',answers:{goal:'structure',structure_goal:'unusual'}},
    {label:'Possible changes in the process',answers:{goal:'time',time_goal:'change'}},
  ],
  patterns: [{label:'Items that occur together',answers:{goal:'structure',structure_goal:'cooccurrence'}}],
  dimension_reduction: [{label:'Fewer variables or components',answers:{goal:'structure',structure_goal:'dimensions'}}],
  optimization: [
    {label:'Optimize a linear goal under constraints',method:'linear_programming'},
    {label:'Optimize with whole-number decisions and constraints',method:'mixed_integer_programming'},
  ],
  survival: [
    {label:'Estimate the chance of remaining event-free over time',method:'kaplan_meier'},
    {label:'Relate other values to the rate of an event',method:'cox_ph'},
  ],
};

export function exploredGuideColumn(dataset:Dataset|null,focus?:ExplorationFocus|null){
  if(!dataset || focus?.datasetId!==dataset.id || focus.tab!=='distribution' || focus.selection!=='explicit')return undefined;
  return dataset.columns.some(column=>column.name===focus.column)?focus.column:undefined;
}
