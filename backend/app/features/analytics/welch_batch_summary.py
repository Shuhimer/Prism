"""Fixed aggregate fields for Welch batch tables; never observation rows."""


def fields(receipt):
    if not isinstance(receipt,dict):return {}
    result={key:receipt.get(key) for key in ['test_status','statistic_status','p_status','source_rows','eligible_rows','test_rows','group_count']}
    result['group_counts']='; '.join(f"{str(group.get('label',''))[:200]}: valid={group.get('valid_rows')}/source={group.get('source_rows')} ({group.get('eligibility_status')})" for group in receipt.get('groups',[])[:20])
    return result
