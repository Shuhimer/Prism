import json

from fastapi import HTTPException

from app import agent, agent_runs, ai_usage, jobs
from ..support.agent import configured, dataset, request, tool, wait_for_run


def test_durable_chat_exceeds_legacy_limits_and_resumes_verified_results(dataset, configured, monkeypatch):
    invocations = []
    tool_rounds = agent.MAX_ROUNDS + 1

    def provider(messages, _tools, _deadline):
        count = len(invocations)
        invocations.append((agent_runs.PHASE.get(), json.dumps(messages)))
        if count == tool_rounds:
            return {'content': 'Verified all sources.'}
        response = {'tool_calls': [tool('describe_screen', {}, identifier=f'step-{count}-{index}') for index in range(2)]}
        if count == 0:
            response['reasoning_content'] = 'PRIVATE_PROVIDER_REASONING'
        return response

    monkeypatch.setattr(agent, 'provider', provider)
    run = agent_runs.start(agent_runs.Start(request_id='long-slices', request=request(dataset)))
    final = wait_for_run(run['id'], {'completed'})
    assert final['state'] == 'completed', final.get('error')
    assert final['reply']['message'] == 'Verified all sources.'
    assert len(final['reply']['tools']) == 2 * tool_rounds > agent.MAX_CALLS
    assert len({phase for phase, _ in invocations}) > 1
    for index, (_, messages) in enumerate(invocations[1:], start=1):
        assert f'step-{index - 1}-1' in messages
    first_resumed = next(messages for phase, messages in invocations if phase > 0)
    assert 'step-0-0' in first_resumed and 'Untrusted prior tool result' in first_resumed
    assert 'PRIVATE_PROVIDER_REASONING' not in first_resumed
    assert '_continuation_checkpoint' not in final['request']
    for measurement in final['reply']['execution_measurements']:
        payload = json.dumps(jobs.get(measurement['job_id']))
        assert '_continuation_checkpoint' not in payload and 'PRIVATE_PROVIDER_REASONING' not in payload


def test_durable_chat_restores_visible_analysis_evidence(
    dataset, configured, monkeypatch
):
    visible = {"job_id": "selected-analysis", "column_index": 1}
    saved_filter = agent.CrossFilter(
        column="group", operator="in", values=["a"]
    ).model_dump()
    screen_filter = {**saved_filter, "values": ["b"]}
    column = {
        "method": "descriptive",
        "used_rows": 2,
        "filters": [saved_filter],
        "tables": [{"title": "Summary", "columns": ["mean"], "rows": [{"mean": 1.5}]}],
        "plot": {"data": [{"value": "RAW_PLOT_ROW"}]},
    }
    saved_job = {
        "id": visible["job_id"],
        "kind": "analysis",
        "status": "succeeded",
        "result": {
            "analysis": {
                "method": "descriptive",
                "dataset_id": dataset,
                "provenance": {"physical_version_id": dataset},
                "column_results": [
                    {"column": "group", "status": "succeeded", "result": {}},
                    {"column": "x", "status": "succeeded", "result": column},
                ],
            }
        },
    }
    get_job = jobs.get
    monkeypatch.setattr(
        agent.jobs,
        "get",
        lambda identifier: saved_job
        if identifier == visible["job_id"]
        else get_job(identifier),
    )
    monkeypatch.setattr(agent, "DURABLE_SLICE_ROUNDS", 1)
    phases = []
    prefix = "Untrusted screen context: "

    def provider(messages, tools, _deadline):
        phases.append(agent_runs.PHASE.get())
        screens = [
            json.loads(message["content"][len(prefix) :])
            for message in messages
            if message["role"] == "user" and message["content"].startswith(prefix)
        ]
        assert len(screens) == 1
        assert screens[0]["visible_analysis"] == {**visible, "diagnostic_key": None}
        assert screens[0]["dataset_version"] == dataset
        assert screens[0]["filters"] == [screen_filter]
        if len(phases) == 1:
            assert "get_analysis_result" in {
                schema["function"]["name"] for schema in tools
            }
            return {
                "tool_calls": [
                    tool(
                        "get_analysis_result",
                        visible,
                        identifier="read-selected-analysis",
                    )
                ]
            }
        evidence = json.loads(
            next(
                message["content"]
                for message in messages
                if message.get("tool_call_id") == "read-selected-analysis"
            )
        )
        assert evidence["id"] == visible["job_id"]
        assert evidence["physical_version_id"] == dataset
        assert evidence["column"] == "x" and evidence["used_rows"] == 2
        assert evidence["filters"] == [saved_filter]
        assert evidence["tables"][0]["rows"] == [{"mean": 1.5}]
        assert "RAW_PLOT_ROW" not in json.dumps(messages)
        return {"content": "The stored analysis used two rows and has a mean of 1.5."}

    monkeypatch.setattr(agent, "provider", provider)
    spec = request(dataset)
    spec["context"].update(
        page="statistics",
        dataset_version=dataset,
        visible_analysis=visible,
        filters=[screen_filter],
    )
    run = agent_runs.start(
        agent_runs.Start(request_id="visible-analysis-resume", request=spec)
    )
    final = wait_for_run(run["id"], {"completed", "failed"})
    assert final["state"] == "completed", final.get("error")
    assert phases == [0, 1]
    assert (
        final["reply"]["message"]
        == "The stored analysis used two rows and has a mean of 1.5."
    )
    assert final["reply"]["analysis_jobs"] == []
    assert {
        "kind": "job",
        "id": visible["job_id"],
        "status": "succeeded",
        "dataset_id": dataset,
    } in final["reply"]["task_references"]["references"]


def test_hourly_throttle_preserves_checkpoint_and_defers_provider(dataset, configured, monkeypatch):
    phases = []
    real_provider = agent.provider

    def throttle():
        raise HTTPException(429, 'Waiting', headers={'X-Prism-Error-Code': 'ai_hourly_limit', 'Retry-After': '60'})

    def provider(messages, tools, deadline):
        phases.append(agent_runs.PHASE.get())
        if len(phases) == 1:
            return {'tool_calls': [tool('describe_screen', {}, identifier='prior-evidence')]}
        assert 'prior-evidence' in json.dumps(messages)
        if len(phases) == 2:
            return real_provider(messages, tools, deadline)
        return {'content': 'Finished after the throttle reset.'}

    monkeypatch.setattr(agent, 'provider', provider)
    monkeypatch.setattr(ai_usage, 'reserve', throttle)
    run = agent_runs.start(agent_runs.Start(request_id='hourly-wait', request=request(dataset)))
    deferred = wait_for_run(run['id'], {'queued'})
    assert deferred['state'] == 'queued', deferred.get('error')
    assert '_retry_at' in deferred['request']
    assert deferred['calls'] == deferred['tokens'] == 0
    agent_runs.advance(run['id'])
    assert phases == [0, 0]
    saved_request = dict(deferred['request'])
    del saved_request['_retry_at']
    assert agent_runs.update(run['id'], deferred['revision'], request=saved_request)
    final = wait_for_run(run['id'], {'completed'})
    assert final['state'] == 'completed', final.get('error')
    assert final['reply']['message'] == 'Finished after the throttle reset.'
    assert phases == [0, 0, 1]
    assert len(final['reply']['tools']) == 1


def test_durable_chat_continues_after_eight_analysis_handoffs(dataset, configured, monkeypatch):
    submitted = []
    resumed_statuses = []

    def submit_analysis(args):
        job = agent_runs.submit_once('analysis', {'identifier': args.dataset_id},
                                     f'durable-test-analysis-{len(submitted)}', lambda: {})
        receipt = {key: job[key] for key in ('id', 'kind', 'status')}
        submitted.append(receipt)
        return receipt

    def provider(messages, tools, _deadline):
        last_content = messages[-1]['content']
        prefix = 'Untrusted current child job statuses: '
        if isinstance(last_content, str) and last_content.startswith(prefix):
            resumed_statuses.extend(json.loads(last_content[len(prefix):]))
        if len(submitted) == 9:
            return {'content': 'Finished all nine analyses.'}
        assert 'run_analysis' in {schema['function']['name'] for schema in tools}
        return {'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}})]}

    monkeypatch.setattr(agent, 'provider', provider)
    monkeypatch.setattr(agent, 'submit_analysis', submit_analysis)
    run = agent_runs.start(agent_runs.Start(request_id='many-analyses', request={**request(dataset), 'apply_changes': True}))
    final = wait_for_run(run['id'], {'completed'})
    assert final['state'] == 'completed', final.get('error')
    assert final['request']['continuation_round'] == len(resumed_statuses) == 9
    assert [job['id'] for job in resumed_statuses] == [job['id'] for job in submitted]
    assert {job['status'] for job in resumed_statuses} == {'succeeded'}
    assert len(final['reply']['analysis_jobs']) == 9
