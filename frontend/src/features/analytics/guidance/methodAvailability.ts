import generated from '../analysisCatalog.generated.json';
import {number} from '../../../api';
import {t,tx} from '../../../i18n';
import {sampleIssue,type SampleRequirement} from './sampleAvailability';

const requirements=(generated as unknown as {sample_requirements?:Record<string,SampleRequirement>}).sample_requirements||{};
export function methodSampleReason(method:string,rows:unknown):string|undefined {
  const issue=sampleIssue(rows,requirements[method]);
  if(!issue)return undefined;
  return [tx('Requires at least {0} rows; this dataset has {1}.',[number(issue.minimum),number(issue.available)]).join(''),t(issue.reason)].filter(Boolean).join(' ');
}
