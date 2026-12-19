"""Run exact, mask-aware CNMF-01 cosine endpoint comparison on archived fits."""
import json

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.diagnostics.cnmf_filter_consensus import CONDITIONS
from bami.diagnostics.cnmf_filter_scores import RUN, compare_filters, cosine_endpoint_mean
from bami.diagnostics.control_preprocessing import positive_separation_rate


def main() -> None:
    """Compare all eight arms in one diagnostic, reusing exact pair calculations."""
    inputs = (
        input("candidates", path="inputs/factorial_remove_clip_candidates.npz", data_role=DataRole.TRAIN),
        input("calibration", source=artifact(RUN,"density_calibration",stage="replay_density_calibration")),
        *(input(c, source=artifact(RUN,"clustering",stage=f"fit_{c}_consensus"), path=f"inputs/{c}/clustering.npz") for c in CONDITIONS),
    )
    comparison = stage(compare_filters, stage_id="compare_filters", inputs=inputs,
        outputs={"scores":output(relative_path="scores.json",data_role=DataRole.TRAIN)},
        computations=(cosine_endpoint_mean, positive_separation_rate), file_access="unrestricted", reuse="never")
    study = experiment(experiment_id="cnmf_filter_scores_v2", variants=(variant("remove_intercept_clip",
        stages=(comparison,), estimator=comparison.outputs["scores"]),),replicates=(replicate(seed=9),))
    print("Launching eight mask-aware comparisons.", flush=True)
    run = execution.run(plan(experiment=study,framework="numpy"))
    print(f"Run {run.run_id}; waiting for publication.", flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing publication")
    p = publication_status(run.publication_path,wait=True)
    if p.status != "complete":
        raise RuntimeError(p.error)
    print(json.dumps(json.loads(run.output.read_bytes())["report"],indent=2),flush=True)


if __name__ == "__main__":
    main()
