"""Bounded agent views of the shared, full-schema recommendation engine."""
from ..analytics.feature_candidates import recommend
from ..analytics.agent_inputs import selection_contract
from ... import storage
from .recovery import InputFailure


def resolve_features(args):
    if getattr(args, 'feature_selection', 'explicit') == 'explicit':
        if 'features' in args.config.model_fields_set:
            return args
        # The public analysis API retains its legacy omitted-list default.
        # Agent execution always validates a deliberate selection instead.
        return args.model_copy(update={'config': args.config.model_copy(update={'features': []})})
    if args.config.features:
        raise InputFailure('analysis_selection_invalid', ['Omit the explicit features list when requesting all_columns.'])
    if args.config.method == 'descriptive':
        profile = storage.metadata_profile(args.dataset_id)
        config = args.config.model_copy(update={'features': [column['name'] for column in profile['columns']]})
    elif args.config.method == 'mutual_information':
        parameters = dict(args.config.algorithm_parameters)
        if parameters.get('predictor_scope', 'all_numeric') != 'all_numeric':
            raise InputFailure('analysis_selection_invalid', ['all_columns requires the all_numeric predictor scope.'])
        parameters['predictor_scope'] = 'all_numeric'
        config = args.config.model_copy(update={'algorithm_parameters': parameters})
    else:
        raise InputFailure('analysis_selection_invalid', ['all_columns is available for descriptive statistics and mutual information screening. Choose explicit predictors for model fitting.'])
    return args.model_copy(update={'config': config, 'feature_selection': 'explicit'})


@storage.pinned_entry
def recommendations(args):
    result = recommend(args.dataset_id, args.config)
    available = {column['name'] for column in storage.get(args.dataset_id)['columns']}
    roles = selection_contract(args.config.method)['required_roles']
    def assigned(role):
        return args.config.order_keys if role == 'order_column' else [getattr(args.config, role)]
    missing = [role for role in roles if not assigned(role) or any(name not in available for name in assigned(role))]
    result.update(missing_roles=missing, roles_complete=not missing)
    if missing:
        result['selected'] = []
        result['warnings'].append('Assign the missing semantic roles from metadata and the user objective, then request recommendations again. Ask the user only if the intended outcome or study design is ambiguous.')
    total_selected, total_candidates = len(result['selected']), len(result['candidates'])
    end = args.offset + args.limit
    result.update(total_recommended=total_selected, total_candidates=total_candidates,
                  selected=result['selected'][args.offset:end],
                  candidates=result['candidates'][args.offset:end], offset=args.offset,
                  next_offset=end if end < max(total_selected, total_candidates) else None)
    result['scope_note'] = ('Unfiltered whole-schema screening, paginated output; follow next_offset '
                            'to collect all selected names. Current filters and joint missingness still require validation.')
    return result
