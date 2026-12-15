# Restart separation checklist

[Scientific contract](../contracts/portable-metrics.md) · [VIPER implementation progress](https://github.com/pvd232/viper/blob/feat/portable-metrics/checklists/portable-metrics.md) · [Pinned placement rules](https://github.com/pvd232/viper/blob/64fb754e3d57e0495da70c60dd9d85e2784227cf/checklists/portable-metrics.md#where-files-go)

The two repositories share step IDs. Only the application work is tracked here. A change in one repository leaves the other repository’s checks open until its own evidence is available.

## Work in private BAMI

- [ ] **PM-05 · Select candidates.** Use the [source grouping rule](../contracts/portable-metrics.md#pm-05--candidate-selection) with the VIPER collection primitive. Compare candidate positions and counts against the original assignment matrix. Exercise unequal group sizes, absent programs, duplicate witnesses, distinct identical vectors and nonunit means. Reject reordered genes and renormalized means.
- [ ] **PM-09 · Reproduce the comparison table.** After PM-08 and the BAMI part of PM-05, pin the implementing VIPER revision and both approved checker builds. Recheck all 171 portable center scores. Run the [three comparison rules](../contracts/portable-metrics.md#reference-and-comparison-rules) over the 51 pairs and 1,978 rows. Reject a missing comparison replaced by a duplicate. Reload independently on both hosts and retain the keyed comparison report.

## Where files go

Use the same `portable-metrics` slug for the [contract](../contracts/portable-metrics.md), [checklist](portable-metrics.md) and evidence. Keep the scientific data, application-specific scripts and results in private BAMI. Work from the [application baseline](https://github.com/pvd232/bami/tree/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9) for executable changes.

| Purpose | Location and naming |
|---|---|
| Reusable assertions and small examples | [Program tests](https://github.com/pvd232/bami/tree/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/tests/programs) using `test_<behavior>.py`. Use synthetic inputs for everyday regressions. |
| Saved-fit verification and benchmarks | [Application scripts](https://github.com/pvd232/bami/tree/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/scripts) using `verify_<behavior>.py` and `benchmark_<behavior>.py`. Include the reproduction command. Follow the [script conventions](../scripts/AGENTS.md). |
| Retained evidence | `evidence/portable-metrics/PM-09/<run-id>/` for a small summary or manifest. Use `PM-05` for selection checks. Preserve a distinct run ID or attempt for each rerun. |
| Scientific interpretation | [Reports](../reports/) link to the exact inputs, measurement addresses and verification records behind the displayed values. |
| Large or generated outputs | Use the [configured VIPER storage](https://github.com/pvd232/bami/blob/ad46ba5c1d91aa5bb7ed53f2ceb1b1a39af73ee9/viper.toml) for durable run artifacts. Retain version pointers and digests in Git after verified publication. Keep local scratch and short-lived logs out of Git. |

A step ID identifies the change. A run ID identifies an execution. The storage prefix belongs to the workspace configuration. Keep those three identities separate.

## Close a step

Use `[PM-05]` or `[PM-09]` in the implementing commit subject. A combined commit can carry one `PairBlock` trailer per step. Preserve IDs when squashing. Record the tested BAMI and VIPER commits, command, host, inputs, checker digest, result and evidence link beside each completed item or in its linked summary. Reopen the item when the evidence becomes stale.

This work uses ordinary Git review, focused proofs and tests. The existing [reuse proof](../evidence/entity-resolution/reuse/production/MetricReuse.lean) stays at its historical address. New reusable checks live with source or tests.
