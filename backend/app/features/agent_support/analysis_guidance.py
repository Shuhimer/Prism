"""Read-only statistical guidance shared with the UI; never infer a study design."""
from ..analytics.guidance import guide
from .recovery import InputFailure


def guidance(args):
    try:
        result = guide(args.answers)
    except ValueError:
        # Do not echo arbitrary submitted node IDs, values or internal errors.
        raise InputFailure('analysis_guidance_invalid', [
            'Use the returned question node IDs and option values on one active path. '
            'Remove descendant answers after changing a previous answer, or restart with answers:{}.'
        ]) from None
    result['next_action'] = (
        'Resolve this question from explicit user intent or ask_user. Offer up to three '
        'short suggested answers and allow free text. Do not infer paired or independent '
        'observations from schema, equal group sizes, variance or a normality p-value.'
        if result['status'] == 'question' else
        'Clarify the study design before an inferential analysis. Descriptive exploration '
        'does not settle the missing assumptions.'
        if result['status'] == 'clarify' else
        'Explain why a candidate fits and what it estimates. Read analysis_catalog for its '
        'input contracts, assign semantic roles, recommend features, and validate the exact '
        'filtered inputs before running. These suggestions are not executed analyses.'
    )
    return result
