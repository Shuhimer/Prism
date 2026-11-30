# Operations guide

English · [한국어](README.ko.md)

Management commands use the PostgreSQL and object storage configured for the target environment. [Documentation index](../README.md) · [Installation guide](../install/README.md)

| Task | Procedure |
| --- | --- |
| Check a deployment before serving users | [Post-install checks](../install/06-operations.md) · [Production acceptance (Korean)](production-readiness.md) |
| Inspect queued jobs, error rates and free storage | [Monitoring and storage cleanup](monitoring-gc.md) |
| Manage audit history, trash retention and report delivery | [Retention and scheduled reports](retention-reporting.md) |
| Operate AI providers and jobs | [AI operations](ai-agent.md) |
| Back up PostgreSQL and object storage and rehearse recovery | [Backup and isolated restore](backup-restore.md) |

<a id="복원-리허설검증-기록"></a>

## Recovery rehearsal

For a recovery rehearsal, start with an empty restore environment. Follow the backup, restore and verification commands in order and record exit codes and evidence as described in the recovery procedure.
