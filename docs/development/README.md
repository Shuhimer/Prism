# Developer guide

English · [한국어](README.ko.md)

Use a Git checkout for development. It includes tests, browser QA tools and historical validation records. [Documentation index](../README.md)

| Task | Reference |
| --- | --- |
| Locate a module | [Module boundaries](modules.md) · [Service architecture](../architecture/service.md) |
| Reuse UI and logic | [Reusable components](reusable-components.md) |
| Change data processing or an API | [Data implementation reference](data-reference.md) |
| Extend models, charts or agent tools | [Analysis contracts](analysis-contracts.md) |
| Verify a change | [Module and integration tests](testing.md) · [Browser testing](browser-testing.md) |
| Check a method or connector against its sources | [Technical references](references/README.md) |
| Plan upcoming improvements | [Improvement roadmap](roadmap.md) · [Implementation plan](implementation-plan.md) · [Acceptance tests](acceptance-plan.md) · [Release readiness](release-readiness.md) |

## Documenting a user workflow

1. Carry out the steps in the current application with synthetic or example data. Capture the desktop layout for desktop instructions and the mobile layout for mobile instructions. Match the application language to the guide you are updating.
2. Show the relevant control and its result. Describe the selection and what changes. The first dashboard tutorial links to its example sales CSV.
3. Keep temporary captures and logs in `.tools/` or `/tmp/`. Store the final guide images under `docs/images/` in the matching language directory, and link them using relative paths.
4. Stage each intended image explicitly, then run `python scripts/update_source_archive.py` so guide images are included in the installation ZIP. Keep the English page and its Korean sibling linked.

## Chart and analysis contracts

For calculated coordinates, saved model versions and prediction compatibility, see [analysis contracts](analysis-contracts.md).

## Development agents

Open a trusted checkout and run `codex` from its root. The project defaults to a Sol coordinator with up to four independent threads and one level of delegation. Luna handles search, summarization and tests. Terra handles routine implementation. Sol handles product planning and complex logic, with Astra available for especially complex work. The configured reasoning effort is medium. [Role and handoff rules](../../AGENTS.md)

For one role, use Python 3.11 or later and a Codex CLI with access to the model. The first command prints the configuration without calling a model. The second takes its task from standard input.

```sh
python3 tools/dev_harness.py implementation --dry-run
printf '%s\n' 'Find the preparation preview API entry point and its tests.' | python3 tools/dev_harness.py research
```

Research is read-only by default. Use `research --test-workspace` when tests must write build artifacts. To check the execution contract without calling a model, run `python3 -m unittest backend.tests.infrastructure.test_dev_harness` from the repository root.
