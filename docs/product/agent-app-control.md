# Ask the agent to work in Prism

**English** · [한국어](agent-app-control.ko.md)

Select **Automatic** or a permitted personal/shared model above the composer. The adjacent model-management button opens registration and settings. A run and its follow-up questions keep the model they started with. If the selected model disappears, choose another before sending. Model capabilities and workspace permissions still apply.

## Use chat in context

The agent receives a text description of the current screen, selection, dataset, chart and filters. Use the target icon to check the scope. Escape dismisses the target popup. The display menu offers a right panel, floating panel and separate window. On wide screens drag the left border of the dock, or focus it and use arrows (10 px), Shift+arrows (50 px), Home or End. Width is remembered locally. At widths up to 1,100 px, expand chat for reading and restore it to return to the workspace. Drafts survive mode changes.

Type a question and send with Enter. Use Shift+Enter or Alt+Enter for another line. Read Markdown tables and code with horizontal scrolling where necessary. When the agent asks about an audience, time period or observation unit, choose a suggested answer or enter your own. Closing the panel leaves a running task active. Use **Stop task** to interrupt it. If the server has already completed the task, its history keeps the completed status and saved results. Closing its originating tab/browser lets the server stop it about two minutes after its last heartbeat. Reopening/reloading the same tab within the reconnect window can resume tracking. Use recent agent tasks to review saved messages and results.

If you move to another screen while a task is waiting for your answer, you can still answer its question. The server resumes the original task with its saved inputs and model. If status updates stop after your answer was accepted, reopen the task in recent tasks to check the result.

## Ask about data

Try “Compare total sales and transaction count by region and show the highest region in a table.” For a whole-workspace question, ask “Find data relevant to sales and costs, check which sources can be linked, and build a report for managers.” The agent can inspect accessible workspace metadata, then search or page through dataset columns using `workspace_metadata` and `dataset_metadata`. Versioned statistics are reused and older missing profiles are generated on demand. Numerical claims require queried evidence. Source-wide statistics and current filtered aggregates answer different questions.

The analysis guide is available to the agent. Ask “Help me choose how to compare these two groups,” answer whether observations are independent or paired, and request the selected guide path or model settings on screen. Request execution separately when ready. The agent inspects required roles and uses full-schema metadata for feature ranking. A business target, event, grouping design or time order cannot reliably be inferred from variance alone. Descriptive statistics can cover all columns server-side. Mutual information can score all numeric candidates or a subset. Other methods enforce their input contract. Recommendations use full-data metadata; execution preflight also checks actual filters and valid rows.

## Build a report over several turns

1. Ask for regional totals and supporting counts. Check whether a ranking covers all groups or only the returned subset.
2. Ask whether average transaction value differs across regions. If needed, clarify the unit of observation. The agent can run a test and attach its saved result together with a chart. Total sales and mean per transaction measure different things.
3. Open the dashboard and ask to rename the current chart and revise its Markdown summary. A title change preserves the existing axes, filters and aggregation.

The agent arranges new dashboard widgets in rows and gives report notes and analysis tables full-width space by default. On an existing dashboard, new widgets go below placed content when space allows. For a targeted change, ask “Set the Regional Sales chart to 800 pixels wide” or “Move the summary to the unplaced widgets.” Specify the widget and the geometry or placement you want to change.

Widget-specific chat uses saved filters plus selections propagated from other widgets and related datasets. If a requested statistical run cannot represent a chart or relationship filter exactly, prepare the correctly filtered dataset first. For a result already open, the agent can refer to the saved run, selected result column or diagnostic without rerunning it. For regression comparison, it can inspect shared holdout RMSE, MAE, R² and training-mean baseline with train/evaluation counts.

<a id="다중-차트와-대시보드-연결"></a>

## Edit multiple charts

A shared-X batch supplies the current Y list, X interpretation, filters and active editing target. Changing the common X, aggregation, zone or filter applies across cards. Replacing Y changes its first selection while retaining the others. Choose the pencil to edit an individual card or open only that chart. The builder can review up to 100 ordinary charts from one dataset, with lazy previews, 3:2 card ratio and adjustable charts per row. Broader multi-dataset, metric, text or analysis reports open in Dashboard Builder. Use **+** for one card or **Send N charts** for all unplaced objects, then size them freely on the canvas. A late proposal does not silently replace more recent changes to the active screen.

## Suggestions, settings and long runs

The agent can open Data, Visualization, Analysis, Reports and personal/admin settings and use app tools within the caller's permissions. Try “Change my theme to dark,” “Set my time zone to Asia/Seoul,” or “Show our log retention policy.” Administrative changes require the appropriate workspace role. Sensitive operations retain their confirmation, access and revision checks. Secret values are not required in chat.

Service actions include reading/updating profile, theme, locale, time zone, menu and library preferences; managing AI model registrations and capability checks; listing, saving and testing connections; testing SQL and importing permitted tables or objects; renaming datasets and scheduling refreshes; managing relationship models and report schedules; and inspecting saved models, predictions, simulations, history and comparisons. Administrators can also manage workspace defaults, accounts, retention, AI policy and SMTP settings. Operational status, audit entries, version history, trash and restore follow existing access rules.

Suggested next prompts use model and screen context. Examples include missingness in the active column, the selected sampling scope, an infeasible analysis input or a dashboard widget's current filter. Dismiss the suggestions as a group. A widget still loading or with an unknown scope may have no suggestions. Change automatic post-upload recommendations in personal settings.

At an estimated 80% of the model's configured maximum context window, or if conversation transmission reaches its limit earlier, the agent compacts context into a summary of the goal, explicit answers and references to completed steps. Tool details can be loaded when needed. If the screen and mandatory instructions alone cannot fit, narrow the task or use a larger window. A follow-up with changed dataset, version, filters or model settings needs fresh supporting evidence. For asynchronous work distinguish “submitted” and its job ID from a completed result. Use the task history to inspect tool actions and confirmed changes.

Relationship tools can inspect saved mappings, propose candidates, check keys and prepare an analysis dataset along eligible paths. Review new business mappings before saving. [Account roles](accounts.md) · [Running analyses](analytics.md) · [Connected analysis](connected-analysis.md)

## Review changes and evidence

For sensitive changes such as updating an account, restoring an asset, changing retention or saving a delivery schedule, review the proposed operation and its arguments. Check the target, recipients, times and revision when applicable. Choose **Approve** to execute those exact arguments once or **Reject** to leave them unchanged. To change a value, reject the request and describe the replacement. A reply such as “yes” in a previous message cannot authorize the operation. The server rechecks permissions and revisions. If the underlying settings changed, reread them and request the change again. Personal preferences, analysis jobs and routine imports do not have this extra confirmation.

Ask “Which observations were excluded and how should I interpret this result?” The agent receives a review of the recorded cohort, available uncertainty and diagnostics. A sample, a recent window and rows excluded as invalid have different meanings. The review flags potential issues for investigation. A gap of at least 10 percentage points between accuracy and balanced accuracy, or a clustering noise fraction of at least 50%, is a review cue, not an automatic rejection.

If an administrator has [configured an external MCP server](../operations/external-mcp.md), explicitly name the source and task, for example “List the datasets on reports.” Only approved read-only tools are available. External servers receive tool arguments and their results can be sent to your AI provider. Keep credentials and sensitive records out of the prompt.
