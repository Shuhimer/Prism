# Agent quality evaluation

English · [한국어](agent-quality.ko.md)

Run from the repository root with the backend Python environment. The offline self-test runs scripted OpenAI-compatible completions through Prism's provider parser, chat loop, validation and tools. It creates a temporary workspace from six synthetic regional sales records for each case. The analysis cases wait for the real local analysis worker.

```bash
backend/.venv/bin/python tools/agent_quality.py --self-test
```

For a live evaluation, set these environment variables for the provider you want to measure.

| Variable | Value |
| --- | --- |
| `PRISM_AGENT_EVAL_BASE_URL` | OpenAI-compatible API base URL, including the version path where required |
| `PRISM_AGENT_EVAL_API_KEY` | Provider API key |
| `PRISM_AGENT_EVAL_MODEL` | Provider model ID with function calling support |

```bash
backend/.venv/bin/python tools/agent_quality.py --live --repeat 3 > agent-quality.json
```

Live mode sends the synthetic workspace context and tool results to the configured provider and can incur usage charges. The harness uses an isolated local catalog and its own provider configuration. Select individual cases with repeatable `--case` arguments. Use `--timeout` to change the provider inactivity and analysis job wait limits in seconds.

| Case | Pass criteria |
| --- | --- |
| `filtered_chart` | Read the current chart aggregates and identify East with total revenue 52 from the three Online rows. |
| `clarification` | Ask a structured question about independent or repeated measurements before starting an analysis. |
| `apply_chart` | Return one validated client command to create a bar chart summing revenue by region from the intended dataset. |
| `analysis_result` | Submit a descriptive job for revenue, read the completed result, and report its method, six used rows and mean revenue of about 70.333333. |
| `visible_analysis` | Read the saved descriptive result shown on screen and report its method, three Online rows, and mean revenue of about 30.666667. The current screen filter selects Retail. Verify that the agent uses the saved result and submits zero new jobs. |

The JSON report includes the pass count, check results, verified tool names, model call counts, elapsed time and token usage when supplied by the provider. Numeric answers accept a relative or absolute tolerance of one part in a million. Process exit code 1 indicates at least one failed trial. Provider failures include the exception type and status where available so they can be distinguished from failed criteria.

Repeat live trials to compare how often a model clears each case. The offline result verifies the evaluator and fixture. The live result measures these tasks through the backend chat loop and the chart case stops at the validated command returned to the frontend.
