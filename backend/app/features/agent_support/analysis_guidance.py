"""Read-only statistical guidance shared with the UI; never infer a study design."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ..analytics.guidance import MAX_ANSWERS, guide
from .recovery import InputFailure


class AnalysisGuidanceAnswers(BaseModel):
    model_config = ConfigDict(extra='forbid')

    answers: dict[Annotated[str, Field(min_length=1, max_length=80)],
                  Annotated[str, Field(min_length=1, max_length=80)]] = Field(default_factory=dict, max_length=MAX_ANSWERS)


def resolve(answers):
    try:
        return guide(answers)
    except ValueError:
        # Do not echo arbitrary submitted node IDs, values or internal errors.
        raise InputFailure('analysis_guidance_invalid', [
            'Use the returned question node IDs and option values on one active path. '
            'Remove descendant answers after changing a previous answer, or restart with answers:{}.'
        ]) from None


def guidance(args):
    result = resolve(args.answers)
    result['open_app'] = {
        'page': 'statistics', 'analysis_category': 'guide',
        'analysis_guidance': {'answers': result['answers']},
    }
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
    result['handoff'] = (
        'When asked to open this path, use the returned open_app arguments and the intended dataset_id if one is selected. '
        'When asked to set up one of these methods in the UI, also include its exact analysis_method and authorized dataset_id. '
        'Opening the guide or method settings does not submit a job.'
    )
    return result


def handoff(args):
    if args.page != 'statistics' or args.analysis_category != 'guide' or args.settings or args.dialog or args.board_id:
        raise InputFailure('analysis_guidance_invalid', [
            'Set page to statistics and analysis_category to guide for an analysis guide handoff.'
        ])
    result = resolve(args.analysis_guidance.answers if args.analysis_guidance else {})
    if args.analysis_method:
        if args.analysis_method not in {candidate['method'] for candidate in result['recommendations']}:
            raise InputFailure('analysis_guidance_invalid', [
                'Choose a recommended method from the resolved guide path after answering its questions.'
            ])
        if not args.dataset_id:
            raise InputFailure('analysis_guidance_invalid', ['Set dataset_id to the authorized dataset for the method setup.'])
        from ..analytics.availability import availability

        method = availability(args.dataset_id)['methods'][args.analysis_method]
        if method['status'] == 'unavailable':
            raise InputFailure('analysis_method_unavailable', method['reasons'])
    elif args.dataset_id:
        from ..datasets.persisted_profile import read

        read(args.dataset_id)
