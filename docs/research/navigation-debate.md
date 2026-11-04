# Navigation and dataset experience review

Date: 2026-11-04. This is a decision record, not a claim that every proposed safeguard is implemented or validated.

Ten separately instantiated specialist agents each contributed to ten sequential rounds (100 actual contributions). Each round after the first received the preceding round's consolidated contributions. Roles: product information architecture, beginner UX, expert BI, accessibility, visual design, frontend architecture, data governance, statistical visualization, performance, and QA/operations. The records below retain disagreements and corrections, rather than presenting a simulated unanimous discussion.

## Adopted direction

| Area | Decision |
| --- | --- |
| Taxonomy | Data, Visualization, Analysis, Reporting. Data contains Management, Explorer, Preprocessing, and Relationship model. Visualization contains Chart builder; Reporting contains Dashboard builder. Analysis preserves backend-defined purpose categories. |
| Placement | User chooses top **or** left functional navigation; never both. Use the same destinations and active state. Hover disclosure supplements click, keyboard, and touch. |
| Library | Dataset/dashboard browsing is independently shown or hidden. A hidden library has an accessible left-edge restore handle using the same preference. Dataset lists contain no upload/add controls. |
| Management | Acquisition, connection, source deletion, and source type correction belong here. Derived datasets remain discoverable with truthful immediate-parent lineage. Type correction creates a new immutable dataset; source bytes are retained. |
| Preparation | Materialized Join/concat/pivot and workflows belong to Data preprocessing. Semantic relationship mapping remains separate and does not merge datasets. |
| Exploration | Request only the selected column. Numeric histograms and categorical proportions are both required. Show counts, coverage, denominator, Other, and missing/invalid values accurately. First-row previews must never be described as representative samples. |
| State | Layout changes preserve analytical context. Operation targets are distinct from browsing selection. Guard stale requests and preference revisions. |
| Validation | Verify navigation exclusivity, pointer/keyboard/touch behavior, library restoration, permissions, lineage truthfulness, distribution reconciliation, empty/error states, and user-guide paths. Actual test results belong in implementation reports. |

## Rejected or deferred alternatives

- Rejected: simultaneous top and left functional menus; hover-only access; settings-only library recovery; upload controls in dataset lists.
- Rejected after round 1 disagreement: treating materialized Join as a semantic relationship action.
- Rejected: implying correction overwrites source data, inventing missing lineage, or describing unavailable dependency metadata as safe deletion.
- Rejected: eager profiling of all columns or downloading full columns to the browser; treating a bounded response as proof of bounded backend computation.
- Deferred: comprehensive ancestry graph, multi-column profiling, advanced bin controls, and sophisticated cross-tool context transfer. These are not prerequisites for the requested basic management/exploration separation.
- Full-dataset profiling requires explicit backend capability and measured cost; bounded preview summaries are acceptable only with visible, accurate scope.

## Implementation allocation

Root owns shared navigation, preference persistence, page wiring, agent navigation context, and navigation documentation/screenshots. Frontend architecture owns Management and the source/preparation split in Modeler. Governance owns catalog lineage. Statistics owns Explorer UI. Performance owns bounded distribution computation. QA owns user-guide alignment. These assignments do not replace tests or establish completion by themselves.

## Debate records

### Round 1: Priorities and evidence

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
Agreement: Keep the four required sections and mutually exclusive top/left function navigation; predictable structure benefits assistive technology and keyboard users.
Challenge/tradeoff: Hover expansion saves space but cannot define access. Collapsed left navigation and Windows-like top menus risk hidden focus, accidental dismissals, and inappropriate ARIA menu semantics.
Concrete action: Use semantic navigation links plus explicit disclosure buttons with aria-expanded and aria-controls. Support click/touch and Enter/Space; Escape closes temporary disclosures and restores focus. Keep a submenu open while focus is within it, and make active routes both bold and aria-current="page". Establish visible focus, adequate touch targets, and a mobile disclosure behavior before polishing hover animation.

#### beginner ux

Role: Beginner onboarding/usability
Agreement: The four required categories provide a learnable workflow from acquiring data through presenting results. Keep their labels identical in top and left modes.
Challenge/tradeoff: Beginners will confuse Explorer, preprocessing, and the relationship model if the existing Modeler still exposes import/connect alongside transformations. Collapsed navigation also hides discoverability; hover alone cannot teach the structure.
Concrete action: Give each Data destination a one-sentence purpose and a useful empty state: management adds sources, Explorer explains columns, preprocessing changes values or shape, and the relationship model connects datasets. Make category click reveal children and retain an obvious active-location label. In type correction, explicitly say “Creates a new dataset” before submission and show the original-to-derived relationship afterward.

#### data governance

Role: Data governance / source lineage.
Agreement: Data management should expose original and derived datasets together, with immutable definitions and separate online-version status.
Challenge/tradeoff: Moving type correction into management can imply in-place editing, although the operation creates a new dataset. Likewise, placing preparation in preprocessing must not hide its outputs or confuse dependencies with mutable sources.
Concrete action: Define a shared dataset detail contract showing dataset identity, original/derived classification, immediate parents, operation, and online-version status. Label type correction “Create corrected dataset,” then link the resulting asset and its parent. Before source deletion, reveal affected dependents and actual backend deletion semantics; navigation relocation must not invent cascade behavior.

#### expert bi

Role: Expert BI analyst / power user
Agreement: Data / Visualization / Analysis / Reporting matches the working sequence from trusted datasets to published dashboards. Preserve backend-driven Analysis categories and offer a persistent, independently switchable asset library.
Challenge/tradeoff: Moving Modeler operations can make familiar workflows harder to find; derived datasets must remain discoverable beside source datasets without suggesting that correction overwrites originals. Hover menus optimize mouse travel but cannot interrupt chart-building context or hide the active destination.
Concrete action: Establish a destination map: import/connect/type correction in Data management, preparation/pivot in Data preprocessing, joins and relationships in Data relationship model. Show source/derived badges and parent links; preserve selected dataset and unfinished editor state when navigation layout changes.

#### frontend arch

Role: Frontend architecture/state consistency.
Agreement: The four required categories should share one route taxonomy across top and left navigation, with the asset library controlled independently.
Challenge/tradeoff: main.tsx currently couples navigation with page rendering. Duplicating menu definitions for layouts would let labels, active states, and backend-driven analysis entries drift; a wholesale routing rewrite would expand risk unnecessarily.
Concrete action: Introduce one typed navigation model mapping stable route IDs to category, label, and page, with analysis entries adapted from the catalog. Derive both layouts and active ancestry from this model. Keep layout, library visibility, and temporary menu expansion as separate state, and preserve the current page when switching layout.

#### performance

Role: Large-data performance/scalability.
Agreement: Keep SidebarLibrary’s searchable virtualization and decouple its visibility from top/left layout; navigation changes should preserve existing large-library behavior.
Challenge/tradeoff: Explorer distributions and lineage can turn a navigation refactor into expensive full-data scans and graph loads. Preview-derived distributions must not masquerade as complete-dataset statistics, while eagerly rendering every column or dependency will fail at scale.
Concrete action: Define bounded, lazy loads for distributions and lineage; display sample/full-data provenance and load only visible column summaries. Preserve dataset selection across layout switches without refetching unchanged assets, and verify library scrolling and layout switching with thousands of entries before expanding functionality.

#### product ia

Role: Product information architecture
Agreement: Preserve the four user-defined destinations—Data, Visualization, Analysis, Reporting—and their requested children as the stable conceptual model across both layouts.
Challenge/tradeoff: Modeler’s mixed import, preparation, join, and pivot tools currently blur ownership. Renaming routes alone would retain that confusion, while immediately splitting every implementation risks disrupting existing workflows.
Concrete action: Define a route-to-capability ownership map: source onboarding and type correction belong to Data management; transformation belongs to Data preprocessing; relationship definition belongs to Data relationship model. Keep existing reusable screens behind those destinations temporarily, with context-specific entry points. Keep the asset library distinct from functional navigation, and preserve backend-driven Analysis categories.

#### qa operations

Role: QA / operations / regression reliability

Agreement: Preserve the four required work areas and immutable dataset behavior; navigation changes must not change data semantics.

Challenge/tradeoff: Layout, library visibility, route, input mode, and persisted preferences form a larger regression surface than visual snapshots cover. A correct desktop hover demonstration can conceal inaccessible routes, duplicate menus, and refresh failures.

Concrete action: Define a compact behavioral matrix covering top/left × library on/off, active-route emphasis, direct-link refresh, keyboard/click/touch submenu access, and preference reload. Add focused checks that type correction creates a child dataset with lineage, imports remain reachable under Data management, and backend-driven analysis categories render without hard-coded omissions. Prioritize these invariants before cosmetic polish.

#### statistics

Role: Statistical visualization and analytical validity.
Agreement: Explorer belongs under Data and should reveal numeric distributions and categorical proportions before chart building or analysis.
Challenge/tradeoff: Current preview/schema/statistics tables cannot establish distribution shape, and charts computed from a preview can misleadingly imply population coverage. Derived datasets and type correction also change denominators and missingness.
Concrete action: Define Explorer summaries with explicit dataset version, total versus analyzed row counts, missing/invalid counts, and sample/full-data status. Numeric columns need histograms with stated binning; categorical columns need counts and percentages with a clearly labeled denominator and an Other bucket when truncated. Preserve lineage links alongside summaries so users can verify which transformation produced the analyzed population.

#### visual design

Role: Visual hierarchy and interaction polish designer.
Agreement: The four primary categories should anchor both layouts, with consistent names and ordering. Active routes deserve bold text plus a restrained background or marker so selection remains obvious within temporary menus.
Challenge/tradeoff: Windows-like top menus can become dense, while an independent library can visually resemble duplicate navigation. Collapsed left categories also need clear disclosure affordances without competing with route selection.
Concrete action: Define one visual hierarchy: category, child destination, optional descriptive subtitle. Render the asset library as a separately titled searchable resource panel, with a distinct toggle and no functional destinations. Use consistent focus rings, submenu spacing, selected treatment, and generous pointer corridors across top and left layouts.

</details>

### Round 2: Capability ownership

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
Agreement: Beginner UX's identical labels and one-sentence destination purposes make the same tasks recognizable in either layout.
Challenge/tradeoff: Product IA's reuse of existing screens is reasonable only if context-specific entry points remove competing task labels; a destination called Data management that opens a generic Modeler leaves screen-reader and beginner users unsure where they arrived.
Concrete action: Give every destination a matching page heading and accessible navigation name from the shared taxonomy. Mark its link aria-current="page" and expose the current category outside collapsed menus. Keep one functional navigation landmark mounted for the chosen layout, label the asset library separately, and provide a clearly named layout preference. Category disclosure must reveal identical destinations through click, keyboard, or touch.

#### beginner ux

Role: Beginner onboarding/usability
Agreement: Product_ia’s capability ownership map makes the four Data destinations explainable, and data_governance’s “Create corrected dataset” accurately describes the result.
Challenge/tradeoff: Expert_bi places joins and relationships together, but beginners will infer that drawing a relationship merges rows. A materialized Join changes the dataset and should belong to preprocessing; relationships describe how separate datasets connect.
Concrete action: Name the preprocessing operation “Join datasets — create a combined dataset.” Describe the relationship model as “Define connections between datasets without merging them.” For correction, show “Create corrected dataset” and supporting text “Your original dataset stays unchanged”; after success link both the new dataset and its source. Cross-link related operations without duplicating their primary homes.

#### data governance

Role: Data governance / source lineage.
Agreement: expert_bi’s ownership map correctly places type correction in management and preparation/pivot in preprocessing.
Challenge/tradeoff: Source/derived badges alone cannot distinguish a logical source from its online versions. A refreshed online version and a corrected child dataset represent different identity changes; relationship definitions also must not imply a materialized join output exists.
Concrete action: Show logical source identity separately from current online version, and show each immutable derived dataset’s identity and immediate parent dependencies. Type correction explicitly creates a new dataset; version management remains a separate source operation. Label relationship definitions versus generated join datasets distinctly. Link transformation results back to Data management without inventing version pins or lineage details absent from backend metadata.

#### expert bi

Role: Expert BI analyst / power user
Agreement: IA and governance correctly distinguish dataset transformation from semantic relationships. I withdraw my Round 1 placement of Join under the relationship model: Join creates a derived dataset and belongs in Data preprocessing, alongside pivot and preparation.
Challenge/tradeoff: Analysts often call both operations “joining,” so a clean taxonomy alone will not prevent wrong turns. Reusing Modeler without constraining its entry points could preserve the same confusion.
Concrete action: Describe preprocessing Join as “Combine rows into a new dataset” and relationship modeling as “Define links between datasets.” Keep actual relationship behavior unchanged. Link completed transformations to their derived assets in Data management, and preserve input selections when users move between these destinations.

#### frontend arch

Role: Frontend architecture/state consistency.
Agreement: Product IA’s context-specific entry points let us clarify ownership while reusing Modeler internals; beginner UX correctly rejects exposing import tabs in preprocessing.
Challenge/tradeoff: Reusing the entire mixed screen unchanged preserves confusion, while using translated labels as route keys breaks persisted destinations. Joins need one declared owner rather than duplicate screens with diverging state.
Concrete action: Use stable IDs such as data.management, data.explorer, data.preprocessing, data.relationships, visualization.builder, and reporting.builder; retain backend IDs for analysis children. Give Modeler an explicit capability/context prop: management exposes import/connect, preprocessing preparation/pivot, relationships join/model. Migrate legacy route values through one alias map, and preserve selected dataset independently of these destination IDs.

#### performance

Role: Large-data performance/scalability.
Agreement with statistics: Explicit dataset version, analyzed rows, missingness, and sample status make bounded summaries interpretable.
Challenge/tradeoff: Requesting that complete contract for every column on Explorer entry could trigger thousands of scans. The destination boundary must distinguish cheap schema metadata from computed aggregates; navigation itself must never initiate profiling.
Concrete action: Explorer initially requests bounded metadata and existing summaries only. Fetch aggregates for visible or explicitly selected columns through a capped batch request, using version-and-parameter cache keys and cancellation on dataset changes. Return histogram bins and bounded category counts with Other, rather than raw rows; expose unavailable or pending summaries honestly. Keep preprocessing execution outside Explorer’s read-only summary path.

#### product ia

Role: Product information architecture
Agreement: Expert BI correctly identifies the need to preserve familiar join workflows and dataset selection. Frontend architecture’s shared taxonomy will keep these boundaries consistent across layouts.
Challenge/tradeoff: I reject grouping materialized joins with semantic relationships. A join produces a derived dataset; a relationship defines how existing datasets relate without materializing that output. Combining them would contradict the required semantic model and obscure lineage.
Concrete action: Put materialized join, pivot, and preparation in Data preprocessing. Reserve Data relationship model for semantic relationship definitions, with explicit explanatory copy and an honest unsupported state if execution is unavailable. Offer a contextual “Create joined dataset” link into preprocessing without duplicating ownership. Data management lists resulting assets and their lineage.

#### qa operations

Role: QA / operations / regression reliability

Agreement: Product IA’s context-specific entry points and frontend architecture’s single route model reduce migration risk without requiring a routing rewrite.

Challenge/tradeoff: Reusing Modeler can leave import/connect visible inside preprocessing, reset its selected dataset when changing entry context, or strand legacy links. New preference fields can silently replace existing preferences or lose updates when saves share a revision.

Concrete action: Gate the split on tests proving each capability has one intended entry point, legacy destinations resolve predictably, and selected datasets survive layout changes. Verify management correction produces a new child while preprocessing outputs appear in management. Exercise preference save/reload, absent-field defaults, revision conflicts, and retention of theme/language/timezone/default-page values.

#### statistics

Role: Statistical visualization and analytical validity.
Agreement: Beginner UX’s distinction that “Explorer explains columns” gives the clearest boundary: Explorer supplies automatic descriptive summaries; Chart builder constructs user-configured visualizations; Analysis exposes method-specific results and diagnostics.
Challenge/tradeoff: Performance’s bounded, lazy summaries are appropriate, but a preview is often the first rows rather than a representative sample. Labeling it merely “sample” can overstate its inferential value; neither Explorer nor Chart builder should imply statistical significance from distribution shape.
Concrete action: Give Explorer a fixed summary contract with coverage and sampling-method labels, plus a “Continue in Chart builder” action that transfers dataset and column selection. Keep fitted models, hypothesis tests, uncertainty estimates, and method diagnostics inside Analysis, with explicit links back to the analyzed dataset.

#### visual design

Role: Visual hierarchy and interaction polish designer.
Agreement: Product IA’s capability ownership map should define functional destinations; frontend architecture’s shared taxonomy should keep their appearance and selection consistent.
Challenge/tradeoff: Expert BI’s persistent asset library supports rapid switching, but a visually identical left rail would suggest that top mode still has duplicate functional navigation. Different styling alone cannot fix mixed contents.
Concrete action: Title the library “Datasets and dashboards,” place search and asset-type filters inside it, and reserve navigation category names for the actual menu. Separate library asset selection from the page’s active destination using distinct selected treatments and accessible labels. In top mode, keep category menus beside the logo and the optional library below the header; no bottom settings or functional links belong in that panel.

</details>

### Round 3: Navigation interactions

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
Agreement: Visual design's separately labeled asset library avoids conflating asset selection with route selection.
Challenge/tradeoff: Windows-like appearance does not require desktop menubar semantics. Adding role="menu" without arrow-key navigation and focus management would make ordinary navigation harder to use.
Concrete action: Prefer native disclosure buttons and links in a navigation landmark. Tab traverses visible controls; Enter/Space toggles a category; Escape closes it and returns focus to its trigger. Hover may open temporarily, but focus within the disclosure and explicit click opening prevent pointer-leave dismissal. Outside click dismisses without stealing focus. After route activation close temporary menus and focus the destination heading; after layout changes restore focus to an equivalent persistent control. Verify touch never depends on hover.

#### beginner ux

Role: Beginner onboarding/usability
Agreement: Accessibility’s matching headings and visible current category solve the disorientation caused by collapsed menus. Visual_design’s “Datasets and dashboards” title clarifies the optional library’s purpose.
Challenge/tradeoff: Hover-revealed children are fast for experts but can vanish before a beginner understands or selects them; selecting a category must not unexpectedly navigate to an arbitrary child. Layout switching must also feel like rearranging controls, not restarting work.
Concrete action: Category click toggles a persistent disclosure; hover opens it temporarily, and focus keeps it open. Child selection navigates and leaves a clear page heading. Escape and outside click dismiss disclosures. Put “Navigation: Top / Left” and a separate library visibility switch in discoverable preferences, preserving current page and dataset when either changes.

#### data governance

Role: Data governance / source lineage.
Agreement: Visual design’s separate library selection and active destination accurately distinguish the asset being inspected from the operation being performed. Product IA’s correction places materialized joins in preprocessing.
Challenge/tradeoff: A parent-lineage link can silently change the selected dataset while a correction draft remains open, causing users to associate edits with the wrong identity. Hiding the library must not hide the identity of the operation’s target.
Concrete action: Keep a dataset identity label in task content across top/left and library toggles. Make lineage links open explicit dataset details, or clearly transition selection through the existing draft-protection behavior. Category disclosure only reveals destinations; it must never change the dataset or execute an operation.

#### expert bi

Role: Expert BI analyst / power user
Agreement: Visual design correctly separates “Datasets and dashboards” from functional destinations. Asset selection and current page need distinct states because analysts switch data repeatedly within the same tool.
Challenge/tradeoff: Automatically navigating when an asset is selected would undermine that distinction and risk losing a configured chart. Conversely, keeping every submenu expanded would consume the space the collapsed-left preference is intended to recover.
Concrete action: Keep asset selection behavior explicit and consistent with each editor. Hover temporarily reveals a category; click pins its disclosure until dismissed, with keyboard parity and visible active ancestry after closing. Switching top/left or toggling the library must retain the current route, selected dataset, and editor state. Correct architecture’s lingering relationship/join grouping.

#### frontend arch

Role: Frontend architecture/state consistency.
Agreement: Accessibility’s single mounted navigation landmark and visual design’s distinct asset selection prevent duplicate functional menus. I accept Product IA’s correction: materialized join belongs in preprocessing; relationships must not expose it as their implementation.
Challenge/tradeoff: A single expanded-category boolean cannot distinguish temporary hover from deliberate click expansion, and pointer leave can close a submenu containing keyboard focus.
Concrete action: Model disclosures with explicit category and interaction origin; pointer leave clears only transient hover when focus is outside. Click/touch toggles deliberate expansion, Escape dismisses and restores trigger focus, and route activation closes menus. Keep route, selected asset, and editor state above layout-specific navigation components; switching top/left changes chrome without remounting the page.

#### performance

Role: Large-data performance/scalability.
Agreement with accessibility: One mounted functional navigation and a separately labeled asset library provide a simpler interaction and rendering boundary.
Challenge/tradeoff: Hover reveals can accidentally mount expensive destinations, fetch analysis catalogs repeatedly, or rebuild thousands of library rows when only a submenu changed. Statistics is also correct that first-row previews need that exact label, not implied representative sampling.
Concrete action: Opening a category changes disclosure state only; activate routes only through explicit destination selection. Cache the backend catalog independently of disclosures, preserve the virtual library instance across layout changes where practical, and keep page identity stable. Verify repeated hover/open/close and top/left switching produce no profiling requests, no duplicate catalog fetches, and no lost editor selection.

#### product ia

Role: Product information architecture
Agreement: Accessibility’s matching destination headings and visible current category preserve orientation when menus collapse. Visual design correctly distinguishes asset selection from route selection.
Challenge/tradeoff: Frontend architecture’s proposed relationships join/model capability still conflicts with the agreed boundary: materialized Join belongs exclusively in preprocessing. Also, a category click that both navigates and expands creates ambiguous behavior across input methods.
Concrete action: Treat category controls as disclosures and child items as destinations. In both layouts, category click opens children without changing the current page; selecting a child navigates and closes temporary menus. Preserve a visible category/destination breadcrumb when closed. Keep hover expansion temporary and keyboard/click expansion deliberate, and correct the capability map to preprocessing preparation/pivot/join, relationships semantic model only.

#### qa operations

Role: QA / operations / regression reliability

Agreement: Accessibility’s single functional navigation landmark and visual design’s separately labeled asset library make duplicate-navigation checks concrete.

Challenge/tradeoff: Frontend architecture’s Round 2 relationship context still includes Join, contradicting the corrected ownership consensus. Interaction tests would otherwise validate a consistently wrong destination. Temporary hover disclosures also risk closing when users cross the pointer gap or move focus into children.

Concrete action: First update the shared capability map so materialized Join appears only in preprocessing. Then verify pointer travel into submenus, click/touch toggling, Enter/Space disclosure, Escape focus restoration, and focus remaining visible. Switch layout while a submenu is open and assert stale menus disappear, the active page and dataset persist, and library visibility remains independent.

#### statistics

Role: Statistical visualization and analytical validity.
Agreement: Visual design’s separation of library asset selection from active destination is essential: a highlighted dataset identifies analytical input, while a highlighted route identifies the task.
Challenge/tradeoff: Preserving selected datasets alone, as frontend architecture proposes, does not preserve analytical context. Filters, columns, versions, and pending summaries can change the population silently during cross-destination movement.
Concrete action: Switching top/left layout or opening category disclosures must preserve the current input and summary state without computing anything. Explicit dataset selection may refresh summaries, with the dataset identity and coverage visible beside results. A “Continue in Chart builder” link should transfer supported column/filter context and disclose any unsupported settings instead of silently changing the population.

#### visual design

Role: Visual hierarchy and interaction polish designer.
Agreement: Accessibility’s persistent current-category indicator prevents collapsed menus from erasing location; matching headings also reassure users after navigation.
Challenge/tradeoff: Hover previews can flicker across category boundaries and feel inconsistent with click-pinned menus. Animation cannot compensate for uncertain open/close behavior, and bold active text must remain legible without shifting surrounding menu items.
Concrete action: Use brief hover intent and a forgiving pointer corridor, keep disclosures open while hovered or focused, and let click pin a category until explicit dismissal or selection. Distinguish temporary opening from the active destination visually. Reserve label width for bold states, align flyouts consistently, close temporary menus on Escape with focus restoration, and keep the page heading visible after route selection.

</details>

### Round 4: Source and derived lineage

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
Agreement: Data governance's persistent dataset identity and explicit lineage-detail transitions prevent users from associating operations with the wrong dataset.
Challenge/tradeoff: A visual lineage graph alone obscures source/derived relationships for screen-reader users and becomes difficult to traverse by keyboard at scale. Badges distinguished only by color also lose meaning.
Concrete action: Provide a labeled parent/dependent list alongside any graph, using descriptive dataset links and textual source/derived and version labels. Announce successful correction with the new dataset's name and a link to details without unexpectedly moving focus. Before deletion, expose known affected dependencies in readable text and retain keyboard focus inside the existing confirmation dialog, returning it to a surviving control afterward.

#### beginner ux

Role: Beginner onboarding/usability
Agreement: Data_governance’s persistent dataset identity protects beginners when the library is hidden, and explicit details links prevent accidental target changes during correction.
Challenge/tradeoff: “Derived” and “online version” are unfamiliar terms. A graph alone may explain little, while treating every asset as a source obscures why multiple similar names exist after correction or Join.
Concrete action: Use concise badges with explanations: “Source — uploaded or connected” and “Derived — created from other data.” In details, show “Created from,” the operation, and parent names before any graph. After correction say “Created [new name] from [original name]” with an explicit open-result action. Keep refresh/version actions separate, and explain deletion’s actual dependency effects before confirmation using backend-supported facts.

#### data governance

Role: Data governance / source lineage.
Agreement: Statistics correctly requires identity and coverage beside results; the same identity clarity belongs in Data management, independent of library visibility.
Challenge/tradeoff: A complete lineage graph is expensive and often incomplete. Presenting missing metadata as “Original” or an empty dependency list as “Safe to delete” would turn uncertainty into a misleading governance claim.
Concrete action: List sources and derived assets together with metadata-backed classifications, showing “Unknown” when classification is unavailable. Dataset details expose immediate parent links, operation when recorded, and separately labeled online-version state. Load deeper ancestry on demand. Use existing backend dependency checks for deletion and display unavailable dependency information honestly. Correction completion links its new immutable dataset and original parent explicitly.

#### expert bi

Role: Expert BI analyst / power user
Agreement: Governance’s persistent dataset identity and explicit lineage-detail navigation prevent corrections or charts from silently targeting a parent dataset.
Challenge/tradeoff: A combined source/derived library becomes noisy after repeated joins, pivots, and corrections. Hiding derived outputs would break discoverability, while showing an elaborate graph for every selection would slow routine inspection.
Concrete action: List both asset kinds with searchable names, source/derived filters, creation operation, and immediate-parent links in details. Keep the selected identity visible in the working page when the library is hidden. Distinguish online source versions from new derived identities. After transformation success, provide explicit “Inspect result” and “Continue working” choices, preserving the existing input until the user selects the output.

#### frontend arch

Role: Frontend architecture/state consistency.
Agreement: Governance’s warning about parent links changing a correction target identifies a real identity hazard; statistics correctly extends context beyond dataset ID to versions and filters.
Challenge/tradeoff: A global selected-dataset variable is useful for browsing but unsafe as the live authority for an in-progress operation. Lineage metadata can also arrive after selection changes and overwrite the wrong details.
Concrete action: Capture an immutable operation target when starting a correction or transformation, distinct from library selection. Key details and lineage requests by dataset identity and available version identity; cancel obsolete requests and ignore mismatched responses. Open parent details without rebinding active drafts. After success, invalidate asset listings and select the returned child only through the explicit completion transition.

#### performance

Role: Large-data performance/scalability.
Agreement with data_governance: Explicit dataset details for lineage links protect task identity and correction drafts.
Challenge/tradeoff: A complete lineage graph or dependency traversal on every management row scales poorly and may freeze large libraries. Conversely, a truncated dependent list cannot support a claim that deletion has no downstream impact.
Concrete action: List source/derived identity using existing metadata; fetch immediate parents on detail expansion and paginate deeper lineage on demand. Cache immutable definition details by dataset identity, but refresh mutable online-version status separately. For deletion, request authoritative backend impact information rather than inferring completeness from the visible graph. Label partial or unavailable dependency information explicitly and preserve existing backend deletion semantics.

#### product ia

Role: Product information architecture
Agreement: Data governance’s persistent dataset identity and explicit lineage-detail links protect the distinction between browsing an asset and changing an operation’s target.
Challenge/tradeoff: Separating original and derived datasets into independent navigation destinations would fragment discovery and suggest derived outputs are second-class. Conversely, an undifferentiated list hides why two similarly named datasets exist.
Concrete action: Keep one Data management inventory with source/derived classification and optional filters. Dataset detail shows identity, operation, immediate parents, and available version status; unknown metadata remains unknown. Link preprocessing outputs directly to their detail view. Use “Create corrected dataset” for type correction and explain the new asset before execution. Keep lineage traversal inside explicit details until the user deliberately selects an operational input.

#### qa operations

Role: QA / operations / regression reliability

Agreement: Governance’s persistent dataset identity and explicit lineage transitions address a concrete wrong-target risk when the library is hidden.

Challenge/tradeoff: A derived badge is insufficient evidence of correct lineage. Correction, preparation, pivot, and materialized Join may have different parent cardinalities, while online-version refresh must not appear as a newly transformed dataset. Deletion errors can leave stale assets selectable.

Concrete action: Use fixtures covering an original source, corrected child, multi-parent join, and refreshed online source. Assert original identities remain intact, management lists resulting children, parent links resolve accurately, and missing metadata is shown honestly. Exercise lineage navigation with a dirty correction draft and failed deletion; verify target identity, draft protection, and refreshed library/detail state remain consistent.

#### statistics

Role: Statistical visualization and analytical validity.
Agreement: Governance’s persistent dataset identity label prevents confusing an operation target with a lineage parent, particularly when the library is hidden.
Challenge/tradeoff: Lineage identifies origins but does not establish statistical equivalence. A materialized join can multiply rows, and correction can convert invalid values to missing or exclude them; comparing parent and child percentages without denominators can mislead.
Concrete action: Management should show available operation metadata and parent links without inventing transformation guarantees. Explorer should recompute or retrieve summaries for the derived dataset’s own identity, never reuse parent summaries. Where counts are available, display parent/child row counts and missingness separately; flag unknown counts as unavailable. Preserve explicit dataset context when opening lineage details.

#### visual design

Role: Visual hierarchy and interaction polish designer.
Agreement: Governance’s persistent dataset identity prevents library visibility from changing the apparent target of an operation.
Challenge/tradeoff: A richly illustrated lineage graph can obscure the immediate source-to-result relationship and become unusable for dense dependencies. Small source/derived badges also risk confusing dataset identity with version state.
Concrete action: Start dataset details with name, source/derived text, and a separate version/status line. Present immediate parents and transformation as a compact labeled sequence or list, with an optional deeper lineage view. After correction, show the created dataset as the result and its original as an explicitly labeled parent link. Keep these details available in management regardless of library state; avoid color-only identity distinctions or implying unavailable provenance.

</details>

### Round 5: Distribution semantics

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Agreement: Statistics requires summaries tied to the derived dataset's identity and explicit denominators; those facts must accompany both histogram and categorical views in readable text.
- Challenge/tradeoff: Lazy single-column loading reduces work and screen-reader noise, but icon-only selectors, hover-only values, or unexplained Other/missing buckets hide the result from keyboard and touch users.
- Concrete action: Use a labeled native column selector and retain focus while loading. Provide a concise status announcement plus a chart-equivalent table: bin bounds/counts for numeric data, category/count/percentage for top-N data. Distinguish Other from missing values, state denominator and preview coverage, and expose errors/retry without replacing the focused selector. Avoid making every decorative bar a tab stop.

#### beginner ux

Role: Beginner onboarding/usability
- Agreement: Statistics’ requirement for each derived dataset’s own summaries prevents a beginner mistaking a parent’s distribution for the selected result.
- Challenge/tradeoff: One-column lazy loading is understandable only with a clear starting action; an empty chart looks broken. Categorical top-N is useful, but “Other” and missing values mean different things and must not share a bucket.
- Concrete action: Start Explorer with “Choose a column to see its distribution,” searchable column selection, and the selected dataset name. Show numeric histograms or categorical bars automatically by supported type. Label “Other categories” and “Missing values” separately, show analyzed rows and coverage beside the chart, and offer readable counts/percentages. Explain first-row previews plainly; distinguish loading, unavailable, and empty results.

#### data governance

Role: Data governance / source lineage.
- Agreement: Statistics correctly rejects reusing parent summaries for derived children; a join or correction changes the population even when column names remain identical.
- Challenge/tradeoff: Lazy single-column histograms and bounded categorical top-N summaries control cost, but cached results can be misleading if a logical source’s online version changes. Other and missing values must remain distinct, and unknown coverage cannot become a full-data claim.
- Concrete action: Bind each summary to the actual dataset identity, available version identity, column, filters, and aggregation parameters. Display coverage and observation basis alongside results. Invalidate on version changes; where version identity is unavailable, avoid durable version-sensitive reuse. Label Other’s aggregation and missingness denominator explicitly.

#### expert bi

Role: Expert BI analyst / power user
- Agreement: Statistics correctly requires summaries keyed to the derived dataset itself; a joined output can have materially different row counts and missingness than its parents.
- Challenge/tradeoff: A lazy single-column histogram gives useful numeric inspection at bounded cost, but cannot satisfy categorical exploration. Top-N alone hides the long tail, and excluding missing values silently changes the denominator.
- Concrete action: Offer a column picker with type-appropriate summaries: histogram for numeric columns; ranked counts and proportions plus Other and a separate missing count for categorical columns. State denominator, analyzed rows, and preview/full-data coverage beside each result. Keep one selected column initially and preserve it across navigation layout changes.

#### frontend arch

Role: Frontend architecture/state consistency.
Agreement: Statistics’ requirement to summarize a derived dataset under its own identity applies directly to Explorer; parent summaries must never populate child results.
Challenge/tradeoff: A single-column lazy view bounds rendering, but rapid column changes can display stale histograms or categorical results unless request identity includes type and summary parameters. Other and missing are distinct states, not interchangeable remainder buckets.
Concrete action: Use a discriminated summary result for numeric histograms versus categorical top-N counts, with explicit missing/invalid counts, coverage, denominator, and Other. Key requests by dataset/version, column, filters, and parameters; ignore superseded responses. Render loading, empty, unavailable, and error separately, clearing incompatible results immediately when the selected column changes.

#### performance

Role: Large-data performance/scalability.
- Agreement with statistics: Derived datasets require their own versioned summaries; parent summaries cannot stand in for transformed populations.
- Challenge/tradeoff: Lazy single-column histograms bound client rendering, but an exact categorical top-N can still scan a massive high-cardinality column. A bounded response does not guarantee bounded computation; missing values must remain separate from Other.
- Concrete action: Request one selected column initially, cap concurrent aggregate jobs, and reuse cached summaries keyed by dataset/version, filter, column, and bin/top-N parameters. Return numeric bin counts or categorical top-N plus Other and missing counts with coverage, denominator, and approximation labels. Show pending/unavailable states when backend aggregates are absent; never silently download full columns to compensate.

#### product ia

Role: Product information architecture
- Agreement: Statistics’ requirement for summaries tied to the derived dataset’s own identity reinforces Explorer’s ownership of descriptive understanding.
- Challenge/tradeoff: A single-column view is a reasonable first scope, but implementing only numeric histograms would leave categorical proportions—the explicit user requirement—unfulfilled. A chart-builder detour would also confuse automatic exploration with authored visualization.
- Concrete action: Keep one column selector inside Explorer; lazily show a numeric histogram or categorical top-N proportions with Other and separately identified missing values. State analyzed coverage and percentage denominator beside the result, and label preview rows precisely. Preserve schema access and obvious unsupported/loading/error states. Both data types are minimum scope; multi-column overview and chart-builder handoff can follow.

#### qa operations

Role: QA / operations / regression reliability

Agreement: Statistics’ requirement to summarize each derived dataset independently should govern both lazy numeric histograms and categorical proportions.

Challenge/tradeoff: A single-column selector reduces load but creates stale-response races. Top-N truncation can also double-count missing values or conceal dropped categories if Other and the percentage denominator are undefined.

Concrete action: Test rapid dataset/column changes with reversed response order; only the current identity may render. Use fixtures with constant numeric values, empty/all-missing columns, invalid numeric values, and categories exceeding N. Assert histogram totals match analyzed valid rows and categorical counts reconcile with explicitly reported missing/Other totals. Verify coverage labels, accessible count text, and honest unavailable states; navigation disclosure must trigger no summary requests.

#### statistics

Role: Statistical visualization and analytical validity.
- Agreement: Performance’s on-demand detail strategy also fits Explorer: request one selected column’s aggregate rather than scan every column on entry.
- Challenge/tradeoff: Top-N categories hide tail diversity unless Other is explicit; missing values are not an ordinary tail category. Numeric histograms need consistent interval boundaries, a final inclusive endpoint, and honest handling of constant, empty, and invalid data. First-row previews must retain that exact provenance label.
- Concrete action: Show numeric bin counts and boundaries; for categories show top-N counts, Other, and Missing separately. State the percentage denominator and analyzed-row coverage. Keep invalid numeric values separate from valid histogram bins. Offer an accessible values table and an unavailable state when no supported aggregate exists.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Agreement: Statistics’ insistence on derived-dataset-specific summaries and explicit denominators should govern Explorer’s visual hierarchy: dataset, column, coverage, then distribution.
- Challenge/tradeoff: One lazy-loaded column keeps the view readable, but an unlabeled selector hides which columns have summaries. Categorical top-N bars can exaggerate completeness if Other and missing values disappear below the fold.
- Concrete action: Put the column selector beside its type and loading/availability status. Show numeric histograms with visible bin-range labels; use horizontal categorical bars with counts and percentages, an explicit Other row, and separately labeled missing counts. Keep denominator and preview/full-data labels adjacent to the chart, with an accessible values table. Preserve chart space during loading without displaying stale values.

</details>

### Round 6: State and concurrency

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Agreement: Frontend architecture's request identity and superseded-response handling also protect assistive-technology users from hearing results for a previously selected column.
- Challenge/tradeoff: Clearing stale results is necessary, but remounting controls or issuing repeated live announcements can lose focus and make fast selection unusable. Persisting navigation preferences asynchronously adds a separate race when users switch layouts quickly.
- Concrete action: Keep selectors and editor controls mounted; announce only the current request's completion or error through a polite status region. Scope aria-busy to results rather than navigation. After layout switching retain page state and move focus only if its prior control disappears. Save preference changes in order or reconcile revisions, and expose a failed save without reverting focus or silently resetting unrelated preferences.

#### beginner ux

Role: Beginner onboarding/usability
- Agreement: Frontend_arch’s distinct loading and unavailable states stop beginners interpreting old results as the newly selected column. Expert_bi’s preserved column selection makes layout changes predictable.
- Challenge/tradeoff: Optimistic preference switches feel responsive, but silently reverting after a save conflict feels arbitrary. Preserving drafts across cosmetic changes is essential; preserving results under a changed dataset identity is misleading.
- Concrete action: Apply Top/Left and library toggles immediately while preserving task state, then show a concise persistence error and retry if saving fails. Resolve revision conflicts without overwriting unrelated preferences. On dataset changes, keep the new identity visible and clear stale summaries while loading; retain the labeled column control and focus. Keep an operation’s captured target explicit when library browsing changes.

#### data governance

Role: Data governance / source lineage.
- Agreement: Frontend architecture’s superseded-response protection is necessary for summaries and equally necessary for source-version status and lineage details.
- Challenge/tradeoff: Cancelling a request does not prove the server stopped processing it. A completed correction can legitimately produce a child after the user changes library selection; discarding that completion entirely hides a real asset, while selecting it automatically rebinds unrelated work.
- Concrete action: Capture operation identity and target at submission. Reconcile successful returned children into the inventory independently of current selection, with an explicit open-result action. Render detail responses only under matching identity. Keep preference revisions separate from dataset-operation state, and preserve route, target, and draft through layout/library changes.

#### expert bi

Role: Expert BI analyst / power user
- Agreement: Frontend architecture’s superseded-response protection is essential when analysts rapidly compare columns; the selected column and displayed result must always describe the same request.
- Challenge/tradeoff: Preserving editor state across layout changes differs from preserving it across explicit dataset replacement. Reusing incompatible columns or filters after replacement can silently change an analysis, while clearing every setting wastes work.
- Concrete action: Keep layout/library preferences separate from analytical state and save them without overwriting unrelated preferences. On dataset replacement, retain only validated compatible selections and clearly report discarded settings. Hold the operation target stable while a job runs; completion should name its actual input/output and offer explicit output selection even if the user has browsed elsewhere.

#### frontend arch

Role: Frontend architecture/state consistency.
- Agreement: QA’s reversed-response checks and governance’s version-sensitive invalidation define essential state guarantees beyond visual correctness.
- Challenge/tradeoff: Preference writes also race: rapid top/left and library toggles can overwrite each other or unrelated /me fields when sharing a revision. Cancellation alone cannot ensure server writes stop.
- Concrete action: Keep transient disclosure state local, persistent preferences in one controller, and operation inputs independent. Serialize preference writes against the latest revision, coalesce pending changes, and rebase only intended fields after conflicts. Preserve optimistic UI with explicit failure recovery. For reads, attach identity/generation guards in addition to cancellation; invalidate summaries on observed version changes and never derive active operation targets from late responses.

#### performance

Role: Large-data performance/scalability.
- Agreement with frontend_arch: Full request identity and superseded-response guards prevent a late histogram from replacing the current categorical result.
- Challenge/tradeoff: Ignoring stale responses protects correctness but does not stop expensive backend work. Unbounded summary caching also turns rapid exploration into growing browser memory; durable reuse is unsafe without a source version, as governance notes.
- Concrete action: Deduplicate identical in-flight requests, cancel obsolete client work where supported, and bound concurrent backend aggregation with server-side limits. Use a size-limited cache with eviction; avoid durable version-sensitive reuse when version identity is unavailable. Keep disclosure/layout state independent of query identity, so cosmetic changes neither cancel useful work nor launch replacements. Test reversed response order and repeated rapid selections.

#### product ia

Role: Product information architecture
- Agreement: Frontend architecture’s identity-bound requests and distinct result states prevent users from assigning a previous column’s result to the current selection.
- Challenge/tradeoff: Persistent preferences and temporary work state serve different purposes. Saving every disclosure or selected column into global preferences would couple users’ navigation choices to incidental activity and increase revision conflicts.
- Concrete action: Persist navigation layout and library visibility independently through the existing preference mechanism; keep disclosure state transient. Preserve the current destination, dataset, draft, and Explorer column when changing chrome. Treat actual destination or dataset changes as deliberate context transitions. Serialize or safely merge preference writes against revisions, preserving unrelated settings, and show save failure without silently claiming persistence. Document defaults and legacy destination mapping once in the shared taxonomy.

#### qa operations

Role: QA / operations / regression reliability

- Agreement: Frontend architecture’s superseded-response rejection and governance’s version-aware summary identity are necessary correctness rules.
- Challenge/tradeoff: Request cancellation alone does not prevent an already completed response from committing. Optimistic layout/library preferences can also appear saved despite a revision conflict, especially when another preference changes concurrently.
- Concrete action: Use deferred responses to test dataset A→B→A and numeric→categorical transitions, including failures arriving late. Verify only the current request identity commits. Exercise rapid layout/library toggles alongside language changes, rejected saves, and revision conflicts; the latest intended state must either persist or show an actionable failure without overwriting unrelated fields. Confirm layout changes preserve drafts and selected columns without new aggregate requests.

#### statistics

Role: Statistical visualization and analytical validity.
- Agreement: Frontend architecture’s superseded-response guard and governance’s version-aware keys protect the association between an analytical population and its displayed distribution.
- Challenge/tradeoff: Cancelling a request alone cannot prevent a completed older response from rendering. Even matching column names are insufficient across datasets, and partial loading must not combine fresh bin counts with an old denominator.
- Concrete action: Treat counts, boundaries, denominator, missingness, coverage, and approximation metadata as one immutable result tied to a request identity. Commit them together only when that identity matches current selection. Clear or explicitly mark prior results while loading; never relabel them as current. Layout and library preference changes must leave the analytical request identity unchanged.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Agreement: Frontend architecture’s explicit loading, empty, unavailable, and error states prevent stale distributions from appearing valid after a selection changes.
- Challenge/tradeoff: Immediate clearing can cause distracting jumps, while leaving the old chart visible under a new column heading creates false attribution. Optimistic layout preferences similarly need feedback when persistence fails.
- Concrete action: Retain the chart container’s geometry but replace obsolete contents with a clearly labeled loading state tied to the selected dataset and column. Keep selection controls usable and errors local to the summary. Apply layout/library changes immediately while preserving work, then show a restrained save-failure notice with retry if needed; do not silently imply the preference survived reload.

</details>

### Round 7: Accessibility and responsive behavior

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Agreement: Product IA's separation of persistent layout from transient disclosures supports predictable keyboard behavior; the user's Management-only add/upload requirement also keeps library controls focused on asset discovery.
- Challenge/tradeoff: A narrow viewport cannot expose wide top flyouts or a resizable left rail unchanged. Rendering a second responsive menu would duplicate landmarks and focus targets; hiding add controls without explaining the empty library harms discoverability.
- Concrete action: Adapt the selected layout into one accessible disclosure/drawer at narrow widths, preserving preference and destinations. Provide Escape dismissal, visible focus, adequate targets, and focus restoration; trap focus only for a modal drawer. Library empty copy names Data management without add/upload controls. Test keyboard, touch, zoom/reflow, and screen-reader navigation in both layouts with the library toggled.

#### beginner ux

Role: Beginner onboarding/usability
- Agreement: Accessibility’s stable controls and scoped status announcements make loading understandable without disrupting exploration.
- Challenge/tradeoff: Removing upload/add controls from asset lists creates one clear owner, but an empty library can strand first-time users. Narrow screens also conceal category labels if navigation collapses into unexplained icons.
- Concrete action: Keep all creation controls exclusively in Data management. Empty asset lists should say “Add datasets in Data → Data management” as explanatory text, without an add/upload action. Give the actual Management destination a prominent labeled import/connect entry. On narrow screens retain a labeled navigation disclosure and visible page heading; make category expansion work by tap and keyboard. Keep the separate library toggle labeled and preserve selected input when its panel closes.

#### data governance

Role: Data governance / source lineage.
- Agreement: Accessibility’s stable controls and scoped status announcements preserve users’ understanding of which asset a result belongs to, especially during responsive layout changes.
- Challenge/tradeoff: Narrow layouts often hide provenance behind hover or truncate similar dataset names until parent and child become indistinguishable. Moving upload into an asset drawer would also violate the user’s explicit ownership boundary.
- Concrete action: Keep all add/upload/connect actions exclusively in Data management; asset lists remain selection and inspection surfaces. Expose full dataset identity and parent names through keyboard/touch-accessible details, with textual source/derived and separate version labels. Responsive lineage uses readable parent lists; correction completion announces actual input and output without automatically changing the current target.

#### expert bi

Role: Expert BI analyst / power user
- Agreement: Accessibility’s stable selectors and conditional focus restoration preserve efficient keyboard exploration through layout changes. Management alone owns adding sources; the asset library remains selection/search only.
- Challenge/tradeoff: Narrow screens cannot comfortably display navigation, library, and an editor simultaneously. Automatically changing the saved Top/Left preference would undermine user control, while shrinking chart and table workspaces would make inspection impractical.
- Concrete action: Adapt the chosen navigation into an accessible compact disclosure and make the independent library a dismissible panel on narrow screens. Keep dataset identity and the current destination visible in content. Restore focus to the library toggle after dismissal, preserve search and selection, and expose upload/connect exclusively within Data management.

#### frontend arch

Role: Frontend architecture/state consistency.
- Agreement: Accessibility’s stable controls and conditional focus restoration fit a responsive shell that preserves editor identity; the user’s management-only creation boundary simplifies asset-list responsibilities.
- Challenge/tradeoff: CSS-only hiding of alternate navigation can leave duplicate landmarks or focusable controls. Moving an editor between responsive parent trees can remount it and destroy drafts, even when route state survives.
- Concrete action: Keep one stable page outlet and render exactly one functional navigation for the selected layout. Adapt narrow-screen disclosures without persisting a different layout preference; return focus when controls disappear. Make library props selection/search-only, removing add/upload callbacks and buttons entirely. Put creation controls and accessible empty-state instructions exclusively in Data management; verify keyboard and touch access at narrow widths.

#### performance

Role: Large-data performance/scalability.
- Agreement with accessibility: Keep controls mounted and announce only current-request outcomes; responsive layout should preserve focus and ongoing analytical work.
- Challenge/tradeoff: Virtualized asset lists save rendering cost, but offscreen rows can disappear during keyboard navigation or after resizing. Rendering all assets to fix accessibility would regress large inventories, especially on small devices.
- Concrete action: Preserve the focused/active row within the virtual window and scroll keyboard selections into view; retain search and selection across library drawer transitions. Verify thousands of assets at narrow widths, keyboard traversal, and zoom without horizontal navigation overflow. Keep the library selection-only: remove add/upload controls there, with source creation exclusively in Data management. Resizing and drawer opening must not reload inventories or summaries.

#### product ia

Role: Product information architecture
- Agreement: Accessibility’s stable controls and task-preserving layout switches support the same conceptual structure across keyboard, touch, and small screens.
- Challenge/tradeoff: Responsive compression must not reintroduce a second functional menu or place creation shortcuts in the asset library. The latest user direction makes Data management the sole owner of add/upload/connect actions, including empty-state actions.
- Concrete action: Remove creation controls from dataset/dashboard asset lists and leave those lists focused on finding/selecting existing resources. Present adding sources inside Data management only. Keep the chosen Top or Left structure identifiable on narrow screens through disclosures or a drawer, with one mounted functional navigation. Preserve destination labels, current-location text, keyboard dismissal, and a separately controlled library panel without silently changing the saved layout preference.

#### qa operations

Role: QA / operations / regression reliability

- Agreement: Accessibility’s stable controls and selective focus restoration should remain invariant as the viewport or navigation layout changes.
- Challenge/tradeoff: A mobile drawer can accidentally expose a second functional menu or retain keyboard-focusable hidden children. Removing library upload buttons must not leave onboarding unreachable when the library is empty or hidden.
- Concrete action: Test keyboard-only and touch flows at narrow width and zoom, including disclosure, Escape, layout switch, and empty inventory. Assert one visible functional navigation, no focusable hidden links, and reachable Data management upload/connect controls. Inspect both populated and empty asset lists to confirm no add/upload controls remain. Verify chart values tables and parent links remain usable without horizontal page overflow or hover.

#### statistics

Role: Statistical visualization and analytical validity.
- Agreement: Accessibility’s stable selectors and current-request-only announcements preserve analytical orientation during rapid column changes.
- Challenge/tradeoff: Responsive charts that hide axis labels, denominators, or Other/Missing rows to fit a phone change how results are interpreted. Color-only distinctions and hover-only counts make the same facts unavailable to some users.
- Concrete action: Keep dataset, column, coverage, and denominator visible at narrow widths. Provide a keyboard-readable values table with bin boundaries or categorical counts/percentages, separate Other/Missing rows, and textual loading/error states. Allow local table scrolling instead of dropping facts. Honor Management-only acquisition: asset-list empty states explain availability without add/upload controls; source creation remains in Data management.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Agreement: Accessibility’s stable controls and scoped busy states should extend to responsive rearrangement; a narrower viewport must preserve task identity and keyboard location.
- Challenge/tradeoff: Top categories, an optional library, and long translated labels cannot all fit indefinitely. Compressing controls into unlabeled icons or adding upload shortcuts inside asset lists would violate clarity and the user’s ownership rule.
- Concrete action: At narrow widths expose the chosen navigation through a labeled disclosure and show the library as an independently toggled panel, preserving Top/Left preference. Allow label wrapping, visible focus, and generous touch targets. Asset lists contain browsing, search, and selection only; additions and upload actions appear exclusively in Data management. Empty libraries explain the management destination in plain text without embedding add/upload controls.

</details>

### Round 8: Performance and security

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Agreement: Performance's focus-preserving virtualization avoids trading accessible asset selection for an unbounded DOM.
- Challenge/tradeoff: A visually tiny left-edge restore handle can be undiscoverable or unusable by touch; removing the hidden library while focus remains inside it strands keyboard users. Dataset names and category labels also remain untrusted text regardless of accessible-name usage.
- Concrete action: Provide a persistent native button labeled “Show datasets and dashboards” on the left edge, with a generous hit area and visible focus. When hiding a focused library, return focus to that button; restoration preserves search/selection and scrolls the active asset into view. Render labels as text, retain backend authorization for all data actions, and verify panel toggles trigger neither inventory refetches nor profiling.

#### beginner ux

Role: Beginner onboarding/usability
- Agreement: Performance’s preserved search and selection make the library feel continuous when reopening; accessibility’s single functional navigation prevents competing paths.
- Challenge/tradeoff: A hidden library without an obvious return path looks deleted to beginners. Fast cached results are useful, but an access failure must not leave protected dataset names or old chart values presented as current content.
- Concrete action: Always expose a left-edge restore handle when the library is hidden, with accessible name “Show datasets and dashboards,” visible focus, touch-sized target, and a discoverable label. Restore existing search/selection without unnecessary refetches when still authorized. On explicit access rejection, clear unauthorized details and show a concise explanation with a route back to permitted work; do not leak raw server errors.

#### data governance

Role: Data governance / source lineage.
- Agreement: Performance’s retained virtualized library and on-demand lineage avoid loading entire inventories or dependency graphs simply to change layout.
- Challenge/tradeoff: Parent metadata can reveal inaccessible dataset names or source connection details. Client filtering and hiding the library do not establish authorization; cached details may also outlive a workspace or permission change.
- Concrete action: Apply existing server authorization to inventory, lineage, summaries, and deletion-impact responses. Show only permitted metadata, treat unavailable parents honestly, and exclude credentials from provenance displays. Scope caches to user/workspace and clear them on authorization changes. Provide the required labeled, keyboard/touch-accessible left-edge restore handle whenever the library is hidden; restoring it changes visibility without executing data operations.

#### expert bi

Role: Expert BI analyst / power user
- Agreement: Performance’s preserved search, selection, and virtualization support rapid work across large inventories. Opening or restoring the library should not reload an unchanged dataset or summary.
- Challenge/tradeoff: Hidden libraries need immediate recovery, but a tiny edge hit area is difficult to discover and operate. Cached asset and lineage details also must not outlive an account or authorization change.
- Concrete action: Provide the required left-edge restore handle with an accessible “Show datasets and dashboards” label, visible focus, and usable touch target in either layout. Restore library search/scroll context without triggering aggregation. Scope cached inventories and summaries to the authenticated workspace and clear them when that context changes; server authorization remains authoritative for each asset operation.

#### frontend arch

Role: Frontend architecture/state consistency.
- Agreement: Performance’s preserved virtual window and no-refetch drawer transitions fit a library whose search, selection, and cache survive visibility changes.
- Challenge/tradeoff: Retaining a hidden library DOM can leave focusable content; unmounting its state owner loses search and scroll. Neither frontend capability filtering nor removing creation buttons replaces backend authorization.
- Concrete action: Own library state above its visible panel, render a keyboard-accessible left-edge restore handle whenever hidden, and ensure hidden rows cannot receive focus. Bound list rendering and cache retention without reloading on restore. Keep catalog labels rendered as text and existing server permission checks intact. Data management alone renders creation actions; feature visibility never grants authority to execute them.

#### performance

Role: Large-data performance/scalability.
- Agreement with frontend_arch: A stable page outlet and selection-only library keep responsive changes from remounting expensive editors or exposing duplicate creation paths.
- Challenge/tradeoff: Client-side hiding is neither permission enforcement nor cancellation of background work. Shared summary caches can expose another workspace’s data unless authorization context participates in cache scope; hidden libraries can also waste repeated polling.
- Concrete action: Keep backend authorization on asset, lineage, and aggregate requests; scope caches by account/workspace and clear them on context changes. Suspend unnecessary hidden-library refreshes while preserving bounded cached state. Provide the required accessible left-edge restore handle, retaining selection and scroll position when reopened. Measure large-library DOM size and request counts through repeated hide/restore and top/left switches; menu disclosure must launch no aggregation.

#### product ia

Role: Product information architecture
- Agreement: Performance’s preserved library search and selection make reopening a panel a continuation of browsing rather than a new task.
- Challenge/tradeoff: Settings-only recovery hides the asset library’s availability. A left-edge restore handle must remain a panel control, not grow into a competing functional-navigation rail. Likewise, visible destinations cannot imply authorization for their backend operations.
- Concrete action: Add a labeled, keyboard/touch-accessible “Show datasets and dashboards” left-edge handle whenever the library is hidden; it updates the existing show_library preference and restores prior browsing context. Keep it free of upload or destination shortcuts. Reopening should reuse bounded library state without triggering profiling. Preserve backend authorization for dataset details, lineage, and operations; communicate unavailable resources without exposing protected metadata.

#### qa operations

Role: QA / operations / regression reliability

- Agreement: Performance’s preserved virtual window and architecture’s stable page outlet protect large inventories and unfinished work together.
- Challenge/tradeoff: Navigation refactoring can bypass existing permission checks through new entry points, while restore controls can overlap content or become untabbable. A hidden panel must not imply cleared selection or trigger full inventory reloads.
- Concrete action: Verify an accessible left-edge restore handle whenever the library is hidden in both layouts, including narrow screens; activation preserves search/selection and returns usable focus. Measure repeated hide/restore with thousands of assets and assert bounded DOM rows and no redundant summaries. Check unauthorized dataset/lineage access and management actions still respect server permissions, and render untrusted asset/category names as text without executing markup.

#### statistics

Role: Statistical visualization and analytical validity.
- Agreement: Performance’s requirement that resizing and library transitions avoid inventory or summary reloads protects both responsiveness and stable analytical context.
- Challenge/tradeoff: Exact top-N and histograms can remain expensive despite small payloads; approximations are acceptable only with explicit coverage/method labels. Category values and dataset names are untrusted display text, including in chart labels and tables.
- Concrete action: Prefer bounded server aggregates or honestly labeled available previews; never fetch entire columns merely to fill a missing summary. Render labels as text, and keep summary caches scoped to authorized workspace/dataset identity. Provide the required keyboard-accessible left-edge restore handle whenever the library is hidden; restoring it changes visibility without rerunning summaries or changing their population.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Agreement: Performance’s preserved virtual-window focus and retained library search support a responsive panel without rebuilding large inventories.
- Challenge/tradeoff: A tiny restore sliver may look elegant but is easy to miss and hard to activate. Rich HTML for dataset names or analysis labels is unnecessary and creates a rendering/security liability.
- Concrete action: When the library is hidden, show a persistent left-edge restore handle with a clear icon, accessible “Show datasets and dashboards” name, visible focus, and a generous hit area. Position it without covering editor controls; reopening preserves search, scroll, and selection and triggers no aggregate work. Render remote labels as plain text, truncate visually only with an accessible full-name path, and reserve motion for short, reduced-motion-aware transitions.

</details>

### Round 9: Acceptance tests and documentation

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Agreement/acceptance: QA's restore-handle checks should exercise Top/Left × library on/off at narrow widths and zoom. Pass only if one navigation landmark exists, hidden children cannot receive focus, and the named left-edge button restores browsing context without obscuring editor controls.
- Challenge/acceptance: Frontend architecture's bounded virtual list needs behavioral proof beyond a static accessibility scan. Traverse beyond the first rendered rows by keyboard, filter while focused, and hide/restore; focus must remain visible and selected items reachable.
- Concrete action/documentation: Record disclosure keys, pointer/touch behavior, focus restoration, Management-only creation, and accessible chart tables. Manually verify screen-reader names, expanded/current states, result announcements, and touch targets; automated checks supplement these flows rather than establishing complete accessibility.

#### beginner ux

Role: Beginner onboarding/usability
- Agreement/acceptance: Following product_ia, a new user can reach Data management from either layout, find upload/connect there, and find no creation controls in populated or empty asset lists. Documentation explains the four destinations using the same visible labels.
- Challenge/acceptance: Accessibility’s restore handle must be discoverable without instructions: keyboard and touch users can hide/reopen the library at narrow width, retain search and selection, and identify their current dataset throughout.
- Concrete action/acceptance: Walk through source → corrected child → Explorer using a first-time-user script. Verify the original remains identifiable, completion names the child, and histogram or categorical proportions show plain coverage/missing labels. Document Join versus relationships and a failed preference-save recovery; reject generic Modeler headings that contradict the chosen destination.

#### data governance

Role: Data governance / source lineage.
- Agreement: QA’s unauthorized-lineage checks should cover metadata responses as well as operation endpoints; a parent name can itself disclose protected information.
- Challenge/tradeoff: Source/derived classification must derive from actual definition semantics, not a filename, display label, or assumed presence of one parent. Legacy definitions and multi-parent joins need explicit treatment.
- Concrete action: Add focused backend fixtures for uploaded source, corrected child, preparation/pivot child, multi-parent join, and missing metadata. Assert classification, parent identifiers, operation, and separate version status reflect stored facts without secrets. Document unknown classification and parent-availability semantics. Pair frontend acceptance with these fixtures: correction preserves original identity, management exposes outputs, and inaccessible or missing lineage never appears as a verified empty dependency set.

#### expert bi

Role: Expert BI analyst / power user
- Agreement/acceptance: Following performance, configure a chart and a searched, scrolled library; repeatedly switch Top/Left and hide/restore. Accept only if chart settings, dataset, search, and selection survive with bounded rows and no duplicate aggregate requests.
- Challenge/acceptance: Following QA, a visible restore handle is insufficient. Verify keyboard/touch activation in both layouts and narrow viewports, no editor obstruction, and no hidden focusable rows. Confirm asset lists contain no add/upload controls and Management remains reachable.
- Concrete action/documentation: Publish a short task map separating materialized Join from semantic relationships and source refresh from derived creation. Validate a correction-to-Explorer workflow with explicit output selection, accurate lineage, and numeric/categorical coverage labels; list unsupported capabilities honestly.

#### frontend arch

Role: Frontend architecture/state consistency.
- Agreement: QA’s restore-handle and unauthorized-access checks should be behavioral acceptance criteria; accessibility’s focus handoff makes visibility transitions testable.
- Challenge/tradeoff: Snapshot tests cannot prove draft retention, revision safety, or correct dataset identity. Overly broad end-to-end suites would slow a bounded navigation change without isolating those failures.
- Concrete action: Add focused checks for a dirty editor surviving top/left and hide/restore, one mounted navigation, management-only import/connect, and preprocessing-only materialized Join. Verify reversed summary responses, late operation completion without target reassignment, and merged preference writes. Document stable destination IDs, legacy aliases, source/derived versus online-version identity, and left-edge restore behavior. Use integration fixtures for permission boundaries while leaving backend authorization authoritative.

#### performance

Role: Large-data performance/scalability.
- Agreement with qa_operations: Bounded DOM rows and no redundant summaries are measurable acceptance criteria for large inventories, beyond visual snapshots.
- Challenge/tradeoff: Small aggregate payloads do not prove bounded execution. Performance documentation must distinguish a bounded first-row preview from exact whole-dataset profiling; arbitrary latency promises without representative measurements are misleading.
- Concrete action: Add endpoint tests proving one requested column, capped preview rows/category output, reconciled totals, authorization, and explicit coverage/provenance. Exercise high cardinality, missing/invalid values, and constant numerics. For navigation, record request counts and mounted rows during repeated disclosure, layout switches, and hidden-library restoration with thousands of assets. Document observed limits and unavailable aggregate behavior; preserve the user-owned benchmark file without edits.

#### product ia

Role: Product information architecture
- Agreement/acceptance: QA’s restore-handle checks should include Top/Left × library shown/hidden. Accept only one functional navigation, identical destination labels, a visible current location, and a left-edge restore button tied to show_library.
- Challenge/acceptance: Architecture’s selection-only library must hold in empty states too. Assert no add/upload controls in dataset or dashboard lists; verify acquisition remains reachable only through Data management. Test materialized Join under preprocessing and semantic relationships as a separate destination.
- Concrete documentation/action: Publish one ownership table covering routes, capabilities, legacy aliases, and backend-driven Analysis entries. Document source versus derived identity, correction’s new dataset behavior, Explorer coverage labels, preference defaults, and unsupported semantic-model functionality honestly. Treat absent categorical proportions as an unmet requirement, not a documentation-only caveat.

#### qa operations

Role: QA / operations / regression reliability

- Agreement: Accessibility’s named restore button and performance’s request-count checks provide observable acceptance criteria beyond screenshots: both layouts must hide/restore the library by keyboard and touch while preserving task state and avoiding aggregation.
- Challenge/tradeoff: A broad checklist is insufficient evidence. New behavior needs targeted automated assertions plus an actual browser pass; deferred features and unsupported backend summaries cannot be documented as delivered.
- Concrete action: Record results for four layout/library combinations, management-only creation, preprocessing Join ownership, preference reload/conflict, stale-response rejection, categorical/numeric totals, and empty/error states. Document exact commands and browser coverage, separate passed from untested checks, and list retained limitations. Add a short user guide for Top/Left, library restore, immutable correction, lineage, and distribution coverage.

#### statistics

Role: Statistical visualization and analytical validity.
- Agreement: QA’s request-count checks should prove that layout switching and library restoration leave the selected-column population and summary request unchanged.
- Challenge/tradeoff: Attractive snapshots cannot detect denominator errors or misleading first-row coverage. Fixtures must exercise numeric boundary values, constants, missing/invalid values, and categorical tails rather than merely verify bars exist.
- Concrete action: Accept Explorer only when histogram totals reconcile with valid analyzed rows, categories plus Other plus Missing reconcile with the documented denominator, and dataset/column changes reject stale responses. Verify a values table, explicit preview/full coverage, loading/empty/error states, and literal rendering of hostile labels. Document selected-column scope, binning, categorical denominator, and any first-row or approximate limitation beside the user-facing feature description.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Agreement/acceptance: QA’s overlap concern requires checking both layouts with library visible/hidden at desktop, narrow width, and 200% zoom. Accept only if the left-edge restore handle stays visible, focusable, and clear of editor controls; selected routes remain bold without menu jitter.
- Challenge/acceptance: Accessibility’s generous hit area cannot be established by screenshots alone. Verify keyboard focus restoration, touch activation, pointer travel into children, and reduced-motion behavior alongside visual inspection. Long translated labels and similarly named source/derived assets must remain distinguishable.
- Concrete action: Document the visual distinction between functional navigation and asset selection, plus management-only add/upload ownership. Capture representative interaction states and explicitly record any untested viewport/input combination rather than claiming complete responsive coverage.

</details>

### Round 10: Final commitments and caveats

<details>
<summary>Ten specialist contributions</summary>

#### accessibility

Role: Accessibility, keyboard, and touch.
- Must-have agreement: QA's browser evidence must verify one functional navigation, disclosure semantics, click/keyboard/touch access, visible focus, active-route indication, and safe dismissal. Both layouts require a named left-edge library restore button, preserved task state, and no focusable hidden content.
- Must-have commitment: Following statistics, numeric and categorical results need readable equivalent values, coverage/denominator labels, and current-result announcements. Following beginner UX, Management remains the sole creation entry and empty libraries explain its location without creation controls.
- Retained caveat/deferred: Advanced lineage graphs, desktop-style arrow-key menubars, and animation polish may wait. Keyboard/touch access, responsive reflow, and focus preservation cannot. Report actual manual and automated coverage separately; an accessibility scan or screenshot alone does not prove these commitments.

#### beginner ux

Role: Beginner onboarding/usability
- Must-have: Adopt product_ia’s identical destination labels and single-owner capabilities. Data management alone adds sources; preprocessing owns materialized Join; relationships describe separate datasets. Matching headings and concise purpose text must make those boundaries understandable.
- Must-have: Adopt accessibility’s behavioral restore criteria: one functional navigation, click/keyboard/touch disclosures, persistent current location, and a labeled left-edge library restore handle preserving context. Correction explicitly creates a named child; Explorer supplies numeric and categorical summaries with readable coverage and missingness.
- Deferred/caveat: Guided tours, rich lineage graphs, and multi-column overviews can follow. Following QA, document actual browser evidence and unsupported behavior honestly. A tour cannot compensate for unclear labels, and missing categorical proportions or inaccessible restoration remain incomplete requirements rather than optional polish.

#### data governance

Role: Data governance / source lineage.
- Agreement/must-have: Product IA’s source-versus-derived documentation must match backend facts. Management exposes both asset kinds; immutable correction creates a distinct child; materialized Join belongs to preprocessing; online version status remains separate from dataset lineage.
- Commitment/must-have: Following QA, verify catalog metadata with focused source, child, multi-parent, missing-metadata, and authorization fixtures. Return only supported classification, parent identifiers, and operation facts, without source credentials. Preserve current permission and deletion semantics. Frontend identity labels and parent links must consume this contract honestly.
- Retained caveat/deferred: Complete ancestry graphs, inferred historical version pins, and comprehensive deletion-impact visualization can follow. Missing lineage must remain unknown, and untested authorization or operation variants must be reported explicitly rather than claimed complete.

#### expert bi

Role: Expert BI analyst / power user
- Must-have agreement: Following Product IA, commit to four consistent categories, preprocessing-owned materialized Join, separate semantic relationships, and Management-only acquisition. The library has search/selection, independent visibility, and an accessible left-edge restore handle.
- Must-have acceptance: Following architecture and QA, preserve dirty editor, dataset, and library browsing context through layout/visibility changes; demonstrate this in browser checks. Require both numeric and categorical Explorer summaries with accurate identity, coverage, missingness, and accessible counts. Accurate source/derived lineage and explicit correction-result selection remain essential.
- Deferred/caveat: Full lineage graphs, multi-column profiling, advanced handoffs, and new semantic-model execution can follow. Following statistics, bounded first-row summaries are acceptable only when clearly labeled; unavailable or untested behavior must never be reported as delivered.

#### frontend arch

Role: Frontend architecture/state consistency.
- Must-have agreement: Product IA’s ownership table governs one shared taxonomy: Management owns acquisition/correction, preprocessing owns materialized Join/preparation/pivot, and relationships remain semantically distinct. Backend-driven Analysis must retain stable identities.
- Must-have commitment: Following QA, preserve page/draft/input state through Top/Left and library changes; maintain one navigation, management-only creation, and an accessible left-edge restore handle. Protect preference revisions and response identity, with focused behavioral evidence and clearly recorded untested cases.
- Retained caveat/deferred: Governance’s metadata contract must reflect stored facts and authorization; missing lineage stays unknown. Reuse existing screens through explicit contexts, avoiding a full routing rewrite. Defer comprehensive ancestry graphs and advanced multi-column profiling; numeric and categorical Explorer summaries remain required, with honest coverage labels.

#### performance

Role: Large-data performance/scalability.
- Must-have agreement with statistics: Deliver both selected-column numeric histograms and categorical proportions with reconciled counts, explicit first-row coverage when applicable, missing/invalid handling, and bounded category output. Exact population-wide computation is deferred; preview output cannot claim representative sampling.
- Must-have agreement with QA: Preserve virtualized browsing, selected analytical context, and accessible left-edge restoration across both layouts without duplicate aggregation. Bound summary work and reject stale responses; retain authorization on every endpoint and scope retained data to its authorized context.
- Retained caveat/action: Test bounded preview and edge-case aggregate semantics directly, then record actual browser/request-count evidence separately from untested scenarios. Defer multi-column profiling and full lineage graphs. Do not alter the user-owned browser benchmark.

#### product ia

Role: Product information architecture
- Must-have: Accept QA’s evidence standard. Deliver the four required categories through one mutually exclusive Top/Left navigation, independent library visibility, accessible left-edge restore, preserved task context, and identical route ownership. Creation belongs in Data management; materialized Join in preprocessing; semantic relationships remain distinct.
- Must-have: Accept beginner UX’s end-to-end clarity test. Management exposes original/derived assets with truthful lineage; correction creates an identifiable child. Explorer supports numeric distributions and categorical proportions with coverage, denominators, and distinct missing values. Unsupported functionality must remain explicitly incomplete.
- Deferred/caveat: Defer elaborate lineage graphs, multi-column profiling, and sophisticated cross-tool context transfer. Publish the agreed ownership/legacy-route map and actual validation results; a relationship placeholder or numeric-only Explorer cannot be described as full fulfillment.

#### qa operations

Role: QA / operations / regression reliability

- Must-have agreement: Product IA correctly treats categorical proportions as required. Acceptance covers both distribution types, four layout/library combinations, one functional navigation, Management-only acquisition, preprocessing Join, and the accessible left-edge restore handle.
- Must-have evidence: Following architecture and statistics, require targeted checks for draft retention, preference revisions, stale responses, immutable correction/lineage, and reconciled distribution counts. Pair these with an actual keyboard/touch browser walkthrough; report commands, outcomes, and untested cases explicitly.
- Deferred/caveat: Broad end-to-end expansion, exhaustive lineage graphs, and exact whole-dataset profiling may follow. Unknown metadata and bounded previews must remain labeled. Do not claim complete accessibility, security, performance, or semantic-model execution from navigation tests; preserve the user-owned benchmark file.

#### statistics

Role: Statistical visualization and analytical validity.
- Must-have/agreement: Product IA correctly treats categorical proportions as required. Deliver selected-column numeric histograms and categorical top-N plus Other, with missing/invalid counts, dataset/column identity, explicit denominator, and honest first-row/full-data coverage.
- Must-have/action: Following QA and performance, reconcile totals with adversarial fixtures, guard stale responses, preserve analytical state through layout/library toggles, and provide accessible values tables and distinct loading/empty/error states. Never advertise first-row previews as representative samples or whole-dataset inference.
- Deferred/caveat: Multi-column profiling, user-controlled binning, inferential diagnostics, and chart-builder context transfer can follow. Bounded preview summaries satisfy initial exploration only when their limitations stay visible; full-dataset profiling requires separate backend capability and measured cost. Documentation must distinguish delivered behavior from these deferred capabilities.

#### visual design

Role: Visual hierarchy and interaction polish designer.
- Must-have agreement: Product IA’s four layout/library combinations need one coherent visual hierarchy: identical functional labels, bold active destination, separate asset-selection treatment, persistent page/dataset identity, and a visible left-edge restore handle when hidden. Add/upload controls belong exclusively to Data management.
- Must-have caveat: QA and accessibility correctly require browser interaction evidence. Keyboard/touch disclosure, focus restoration, pointer travel, long labels, narrow-width reflow, and non-obscuring restore targets must be checked; attractive screenshots alone cannot establish completion. Explorer requires both numeric and categorical views with adjacent coverage and accessible values.
- Deferred: Elaborate lineage graphs, multi-column overview, decorative animation, and further visual personalization can follow. Prioritize clear parent lists, stable loading geometry, honest unsupported states, and preserving editor work during layout changes.

</details>
