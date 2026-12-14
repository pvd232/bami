"""Compose the BAMI preparation experiment and its diagnostics."""

from viper.authoring import experiment, replicate, variant

from bami import pipeline

preparation = (
    pipeline.K562_DOWNLOAD,
    pipeline.GEARS_K562_DOWNLOAD,
    pipeline.qc,
    pipeline.normalization,
    pipeline.control_panel,
    pipeline.response_panel,
    pipeline.expression,
    pipeline.nuisance,
    pipeline.control_programs,
)


diagnostics = (pipeline.program_diagnostics,)


study = experiment(
    experiment_id="bami_preparation",
    variants=(
        variant(
            "baseline",
            stages=(*preparation, *diagnostics),
            estimator=pipeline.control_programs.outputs["control_programs"],
        ),
    ),
    replicates=(replicate(seed=9),),
)
