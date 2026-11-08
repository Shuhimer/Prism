"""Fixed CI-only summary fields; never infer p-values or simultaneous coverage."""
FIELDS=('estimate','estimate_status','estimate_text','lower','lower_status','lower_text','upper','upper_status','upper_text',
        'method','confidence_level','resamples','resampling_seed','cohort_sampling_seed','tail_replicates','low_tail_resolution','constant')


def fields(value):
    return {key:value.get(key) for key in FIELDS} if isinstance(value,dict) else {key:None for key in FIELDS}


def family(entries):
    successful=sum(entry['status']=='succeeded' for entry in entries)
    return {'requested_intervals':len(entries),'successful_intervals':successful,'failed_intervals':len(entries)-successful,
            'coverage':'pointwise','simultaneous':False}
