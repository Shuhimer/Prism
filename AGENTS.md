# Assigning development work

English · [한국어](AGENTS.ko.md)

The Codex coordinator for this repository assigns each task to the appropriate role. Use the models and reasoning levels in `.codex/agents/*.toml`. An explicit model request from the user takes precedence.

| Role | Assignment criteria |
| --- | --- |
| research | Locate code, research sources, summarize findings, or run existing frontend and backend tests. |
| implementation | Implement clearly scoped features, bug fixes, and routine changes. |
| planning | Plan product features, make UX decisions, define contracts between features, and sequence work. |
| algorithms | Develop complex logic, address performance bottlenecks, or implement numerically sensitive calculations. |
| expert | Resolve correctness, concurrency, or architectural questions remaining after Sol's review, or handle work known from the outset to be highly complex across multiple layers. |

Start planning and complex implementation with Sol. When escalating to Astra, provide the problem, the evidence already gathered, and the completion criteria. Report any required model that is unavailable.

## Parallel work and context

- When two or more investigations, implementations, or checks can proceed independently, assign them to subagents in parallel. Make small changes directly. A check that requires a single local command does not require a separate model call.
- Give each agent its goal, relevant paths and symbols, permitted edit scope, and completion criteria. Start agents with fresh context by default. Share repeated search results as paths and summaries.
- Sequence tasks with overlapping writes or dependencies. Subagents must not delegate again or switch branches in the shared checkout. The coordinator integrates and commits.
- Return the changed locations, verification commands and results, and outstanding issues in about five to eight lines. Quote long logs only to explain a failure.
- The coordinator checks contracts between tasks and verifies the integrated result. Rerun checks when inputs change or integration requires them. Exclude tokens, keys, and original user data from handoffs.

## Public documentation

Write source comments and canonical README, installation and user guide pages in English. Keep each Korean guide beside its English counterpart as `<name>.ko.md`. Update the two editions together when changing a documented workflow. Match screenshots and sample column names to the language of the tutorial.
