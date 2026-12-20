from app import agent, agent_runs

from ..support.agent import configured, dataset, request, tool, wait_for_run


def test_legacy_call_budget_is_shared_across_model_turns(
    dataset, configured, monkeypatch
):
    monkeypatch.setattr(agent, "MAX_CALLS", 3)
    turns = iter(
        [
            [
                tool("describe_screen", {}, identifier="a"),
                tool("describe_screen", {}, identifier="b"),
            ],
            [
                tool("describe_screen", {}, identifier="c"),
                tool("describe_screen", {}, identifier="d"),
            ],
        ]
    )
    monkeypatch.setattr(agent, "provider", lambda *_: {"tool_calls": next(turns)})

    reply = agent.chat(request(dataset))

    assert [entry["name"] for entry in reply["tools"]] == ["describe_screen"] * 3
    assert "AI 도구 실행 한도" in reply["message"]


def test_durable_output_retry_budget_survives_worker_slice(
    dataset, configured, monkeypatch
):
    monkeypatch.setattr(agent, "DURABLE_SLICE_ROUNDS", 2)
    phases = []

    def provider(*_):
        phases.append(agent_runs.PHASE.get())
        return {"_finish_reason": "length", "tool_calls": [tool("describe_screen", {})]}

    monkeypatch.setattr(agent, "provider", provider)
    run = agent_runs.start(
        agent_runs.Start(request_id="output-retry-budget", request=request(dataset))
    )
    final = wait_for_run(run["id"], {"completed"})

    assert final["state"] == "completed", final.get("error")
    assert phases == [0, 0, 1]
    assert final["reply"]["application_reason"] == "output_limit"
    assert final["reply"]["tools"] == []
