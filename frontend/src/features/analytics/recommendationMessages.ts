const reasons:Record<string,string>={required_role_unavailable:'A required role column is unavailable',complete_constraint_rows_required:'Every constraint row must be complete',constraint_row_limit:'Constraint row limit exceeded',constraint_scale_required:'Rescale constraint coefficients to the supported range',positive_state_type_mismatch:'State type differs from the selected positive state',nonnegative_required:'Nonnegative values required',positive_values_required:'Strictly positive values required',configured_window_too_small:'Configured fitting window is too short',scalar_category_required:'Scalar category type required',category_limit:'Too many categories for this method',complete_ordered_values_required:'Complete finite ordered observations required',sample_too_small:'Configured sample is too small',insufficient_support:'Below minimum item support',numeric_required:'Numeric type required',role_column:'Used as target, group, order or event',insufficient_valid_values:'Too few valid values',no_variation:'No variation',binary_required:'Requires 0/1 indicators',constant:'Constant column',missing_values:'Missing or non-finite values',usable_spread:'Usable spread',identifier_like:'Possible identifier (lower priority)',binary_values:'Binary values',duration_only:'Kaplan–Meier uses the duration column'};
const roleLabels:Record<string,string>={target:'Target variable',group:'Group column',order_column:'Order column',event_column:'Event column (1 event, 0 censored)'};

export function recommendationReasonText(reason:string,translate:(key:string)=>string):string {
 if(reason==='group_cohort_unavailable')return translate('Group requirements are unmet');
 return translate(reasons[reason]||reason);
}

/** The service prefixes known role IDs; translate their label and message independently. */
export function recommendationWarningText(warning:string,translate:(key:string)=>string):string {
 const match=/^(target|group|order_column|event_column):\s*(.+)$/.exec(warning);
 return match?`${translate(roleLabels[match[1]])}: ${translate(match[2])}`:translate(warning);
}
