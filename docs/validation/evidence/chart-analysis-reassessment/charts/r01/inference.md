# Charts R01 — independent statistical correctness inventory

Baseline HEAD832fdb1,46 builder kinds. This is the chart track's actual first review, with no additions quota; no product edits. Read current contracts, distribution/aggregate/box paths and actual comparison with analysis equivalents. Three temporary-dataset/native probes were run without modifying repository product files or protected user artifacts.

## P1: automatic KDE/violin bandwidth must respect measurement units

Source `features/visualization/distributions.py:54` uses `max(1e-12,1.06*std*n**(-.2))`. The absolute floor is unrelated to the data's units. Actual KDE of100 equally spaced values[-2,2] has displayed grid width6.9679 and peak density0.247665. Multiplying identical observations by1e-20 produces grid width600000004 in original-unit equivalents and equivalent peak3.9883e-9. This is not a legitimate change of distribution: the default smoothing erased its shape solely through a unit conversion.

Correct the existing KDE/violin statistical kernel, not add another density kind. Use stable dimensionless coordinates/relative representability-aware bandwidth, then explicitly transform density units and applied bandwidth; user-supplied bandwidth remains in stated units. Keep the existing binned approximation and per-group normalization honest, with full finiteN/exclusions/applied bandwidth/algorithm/approximation receipt. Tests must verify x→a*x+b equivariance of density/bandwidth for positivea, integral/count semantics, tiny/huge/constant groups and supplied bandwidth. No new dependency or raw source collection is needed;128-bin summaries remain bounded. Plot/Agent/public evidence must preserve applied settings, raw units and finite display statuses.

## P1: box outlier cap currently invents apparent tail asymmetry

Both `sql_charts.py:83` and extended `distributions.py:48` take the first50 outliers in ascending value order. Actual source1000 zeros +100 values−10 +100 values+10 has200 true outliers; the returned box shows50 points, all−10, with no outlier-total/omitted count fields. Note text says at most50, but the geometry still hides the entire positive tail. The returned count1200 is the whole group, not an outlier omission receipt.

Retain full-source quartiles/fences and compute exact outlierN. Use an explicitly named bounded display policy that preserves both tail extremes or an aggregate outlier view; never imply displayed points constitute every outlier or an unbiased sample. Expose displayed/omittedN and any unequal display allocation. This is a correction to box, not a new chart. Tests: symmetric two-tail fixture, one-tail, ties, exact50/51, groups60/61 and ordinary versus extended/time/group adapters. Source selections remain native group/value semantics; no false row IDs. Counts/quantiles before display reduction, bounded rank/count SQL cost disclosed.

## P2: consolidate equivalent distribution contracts, retaining useful workflows

Normal QQ/ECDF exist as both builder kinds and independent-column analyses, but their implementations differ: builder QQ uses declared Hazen/type7 reference and permits constant/N1 diagnostics; analysis QQ uses scipy.probplot and rejects constants/N<3. Builder ECDF has full-source exact/binned policy, whereas an actual analysis ecdf request with5001 unique values returns422 asking for a smaller sample. These are overlapping algorithms with distinct workbench/dashboard workflows, so removing method IDs would break a legitimate use. Prefer a shared, explicit kernel/receipt policy or clearly named conventions and statuses; preserve existing saved artifacts and per-column analysis semantics. Do not quietly resample to satisfy a rendering limit. Coordinate with the separate analysis track, not duplicate a second implementation.

## Additional contract review and exclusions

Interval bounds are already explicitly supplied min(lower)/max(upper), not inferred CIs (`aggregates.py:17–55`); no new confidence-interval chart is justified merely to relabel that envelope. Repeated supplied intervals may deserve an optional reject/keep-individual policy if peers demonstrate a user need, since taking extrema widens rather than estimates uncertainty, but current notes disclose the existing contract. Bland–Altman agreement, QQ/PACF, missingness and model diagnostic variants already cover their distinct purposes; no additional test/chart is required to meet a count. Ridgeline overlaps grouped KDE/violin unless a distinct normalization/comparison need is specified.

Selection requested: prioritize the two reproduced distribution correctness defects and the cross-track distribution-contract audit. No new chart type is proposed in this initial inventory. Actual UI/render/public gates and both execution adapters must follow any selected fix; this round does not claim those gates completed.
