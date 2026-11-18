# 에이전트 실행 흐름 예시

아래 의사코드는 작업을 저장하는 서버와 화면 변경을 적용하는 클라이언트의 역할을 설명합니다. 실제 요청 필드와 상태는 [API 계약](agent-interface.md)과 [실행 계약](agent-execution.md)을 참고하세요.

```text
on_dataset_registered(dataset):
  show_recommendation_entry(dataset)
  if user_enabled_auto_recommendation: ask_agent('차트와 피쳐를 추천', current_screen())

start_run(request, request_id, identity):
  validate_request_and_referenced_dataset(identity)
  persist_owner_scoped_run_with_pinned_inputs(request_id, request)
  submit_phase_once_via_existing_queue()

scheduler_tick(run):
  recheck_owner_membership_inputs_model_and_policy()
  if phase_finished: persist_reply_summary_references_and_question()
  if waiting_jobs and children_finished: enqueue_next_phase_once()
  if waiting_user or ready or paused: await_explicit_user_action()
  # Browser presence is not required for analysis/preparation continuation.

worker_chat(request):
  messages = [server_system_rules, bounded_history, untrusted_screen_context, user_request]
  proposals = []
  for step in bounded_tool_rounds:
    response = compatible_chat_api(messages, registered_tools, timeout, deadline)
    if response.tool_calls:
      for call in bounded_calls(response):
        args = validate_tool_arguments(call)
        result = scoped_tool_dispatch(call.name, args)
        messages += tool_result(result_without_raw_rows_or_secrets)
    else: return validated_reply(response.text, proposals, trace)
  return bounded_partial_reply_with_explicit_limit()

metadata(dataset, columns, filters):
  authorize_dataset(dataset)
  validate_columns_and_filters()
  if no_filters: reuse_registered_profile()
  scan_projected_lazy_parquet_with_filters()
  calculate_bounded_statistics_with_explicit_method_and_scope()
  return json_finite_values_only()

on_widget_filters_changed(filters):
  abort_previous_wait()
  compare_saved_basis_and_mark_stale(filters)

on_generate_clicked(filters):
  authorize_edit_and_current_inputs()
  reserve_workspace_hourly_call_budget()
  enqueue_insight_and_save_run(filters)

shared_insight(grant, widget, filters):
  access = authorize_grant_and_revision()
  widget = load_persisted_agent_widget(access)
  saved = authorize_saved_run_and_current_dataset_access(widget)
  return_sanitized_saved_explanation_with_basis(saved, filters)

```

```text
run_analysis_tool(dataset, config, filters):
  validate_dataset_columns_method_filters()
  child = submit_analysis_job(dataset, config, filters)
  return analysis_job_handle(child)  # no wait inside parent worker

apply_update_proposal(proposal):
  assert target_exists_and_is_editable()
  assert target_matches_original_snapshot()
  apply_validated_patch_via_existing_board_update()

on_analysis_job_finished(job):
  show_actual_metrics_tables_plot(job.result.analysis)
  enable_send_to_dashboard(run_id=job.id)
```
