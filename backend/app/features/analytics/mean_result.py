"""Consistent primary metrics and named pointwise mean-inference receipt."""
def attach(result,receipt):
    result['mean_inference']=receipt
    # Keep the legacy positional statistic/p-value contract for Welch/paired t;
    # one-sample retains mean, interval bounds, t, p as its first five values.
    effect=[('Mean effect','estimate')]
    interval=[('CI lower','ci_lower'),('CI upper','ci_upper')]
    test=[('t','statistic'),('p-value','p_value')]
    leading=effect+interval+test if result.get('method')=='onesample_t' else test+effect+interval
    fields=leading+[('Standard error','standard_error'),('df','df')]
    result['metrics']=[{'label':label,'value':receipt.get(key),'status':receipt.get(key+'_status'),'text':receipt.get(key+'_text')} for label,key in fields]
    table_row=dict(receipt)
    if result.get('method')=='ttest':
        table_row.update(difference=receipt.get('estimate'),degrees_of_freedom=receipt.get('df'))
    result.setdefault('tables',[]).append({'title':'Mean inference','columns':list(table_row),'rows':[table_row]})
    result.setdefault('notes',[]).append(f"Pointwise {receipt['confidence_level']:.1%} mean interval; direction={receipt['direction']}; {receipt['assumptions']}")
    return result
