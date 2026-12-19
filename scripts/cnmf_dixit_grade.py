"""Replay the external Dixit grade in a single VIPER diagnostic."""
import json

from viper import artifact, execution
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.diagnostics.cnmf_dixit_grade import FIT_URI, REFERENCES, grade_dixit_banks
from bami.diagnostics.cnmf_filter_scores import FIT_DIGESTS, cosine_endpoint_mean


def main() -> None:
    """Bind frozen cloud manifests and require certified mean endpoint results."""
    inputs=(
        *(input(c,source=artifact(FIT_URI,"clustering",stage=f"fit_{c}_consensus"),path=f"inputs/{c}/clustering.npz") for c in FIT_DIGESTS),
        *(input(label,source=artifact(info["uri"],"state_signatures",stage="reconstruct_dixit_gene_states"),path=f"inputs/{label}/state_signatures.npz") for label,info in REFERENCES.items()),
    )
    comparison=stage(grade_dixit_banks,stage_id="grade_dixit_banks",inputs=inputs,
        outputs={"grade":output(relative_path="grade.json",data_role=DataRole.BENCHMARK)},
        computations=(cosine_endpoint_mean,),reuse="never")
    study=experiment(experiment_id="cnmf_dixit_grade",variants=(variant("frozen_density_screen",
        stages=(comparison,),estimator=comparison.outputs["grade"]),),replicates=(replicate(seed=9),))
    run=execution.run(plan(experiment=study,framework="numpy"))
    print(f"Run {run.run_id}; waiting for publication.",flush=True)
    if run.publication_path is None:
        raise RuntimeError("Missing publication record")
    p=publication_status(run.publication_path,wait=True)
    if p.status!="complete":
        raise RuntimeError(p.error)
    report=json.loads(run.output.read_bytes())
    for ref,conditions in report.items():
        for c,policies in conditions.items():
            for p,signature in policies.items():
                print(ref,c,p,signature["mean_z_difference"]["reference_one_to_one"]["value"],flush=True)


if __name__=="__main__":
    main()
