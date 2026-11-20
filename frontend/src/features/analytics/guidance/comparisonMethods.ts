import type {AnalysisMethod} from '../../../types';

const questionByMethod:Partial<Record<AnalysisMethod,string>>={
  ttest:'Across {0}, do the means of {1} differ?',
  anova:'Across {0}, do the means of {1} differ?',
  welch_anova:'Across {0}, do the means of {1} differ?',
  kruskal:'Across {0}, do the rank distributions of {1} differ?',
  mannwhitney:'Across {0}, do the rank distributions of {1} differ?',
  levene:'Across {0}, do the variances of {1} differ?',
  bartlett:'Across {0}, do the variances of {1} differ?',
  ks_2samp:'Across {0}, do the distributions of {1} differ?',
};

export function comparisonQuestion(method:AnalysisMethod):string|undefined {
  return questionByMethod[method];
}
