"""Run the authenticated Pulver benchmark for frozen CNMF banks."""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.artifacts import Artifact
from viper.authoring import experiment, plan, replicate, stage, variant
from viper.outputs import output
from viper.roles import DataRole

from bami.diagnostics.cnmf_biological_validation import PulverConfig, grade_pulver
from bami.diagnostics.cnmf_filter_scores import cosine_endpoint_mean

BANK_RUNS = {
    "tau_0_5": "01MA8PXNRMXHF3RGM92WSER975",
    "tau_1": "01MA8N9TPD37FKHT3B1BY8X9T5",
    "tau_1_5": "01MA8Q5G4J24J0KS4FRY3RP8QZ",
    "tau_2": "01MA8QCX0CEQABD4JHMZEE1WCZ",
}


def main() -> None:
    """Bind the immutable producer outputs and run scoring after source freeze."""
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--bank",
        action="append",
        metavar="NAME=RUN[:STAGE]",
        help="Select a bank; defaults to the four verified adjusted threshold banks.",
    )
    args = parser.parse_args()
    bindings: dict[str, tuple[str, str]] = {
        name: (run, "fit_shared_consensus") for name, run in BANK_RUNS.items()
    }
    if args.bank:
        bindings.clear()
        for selected in args.bank:
            name, sep, reference = selected.partition("=")
            run, _, stage_id = reference.partition(":")
            if not sep or not (name and run) or name in bindings:
                raise ValueError(f"Invalid bank binding: {selected}")
            bindings[name] = (run, stage_id or "fit_shared_consensus")

    inputs: dict[str, Artifact] = {
        "pulver": artifact(
            "01MA72YCZN6V2CNRS3D94BF8WD",
            "pulver_rhythmicity",
            stage="build_k562_reference_tables",
        ),
        "training": artifact(
            "01MA7P03RK5FPE1M9Z4K2KJFGT",
            "train",
            stage="prepare_cnmf_expression",
        ),
    }
    for name, (run, stage_id) in bindings.items():
        print(f"Resolving {name}: {run}/{stage_id}", flush=True)
        inputs[name] = artifact(run, "consensus", stage=stage_id)

    comparison = stage(
        grade_pulver,
        stage_id="grade_pulver",
        config=PulverConfig(bank_names=tuple(bindings)),
        inputs=inputs,
        outputs={
            "phase_scores": output(
                relative_path="phase_scores.json", data_role=DataRole.BENCHMARK
            ),
        },
        computations=(cosine_endpoint_mean,),
        reuse="never",
    )
    study = experiment(
        experiment_id="cnmf_biological_pulver",
        variants=(
            variant(
                "phase_and_permutation",
                stages=(comparison,),
                estimator=comparison.outputs["phase_scores"],
            ),
        ),
        replicates=(replicate(seed=9),),
    )
    print(
        "Starting Pulver phase recovery and 1,000 paired nulls of each type.",
        flush=True,
    )
    run = execution.run(plan(experiment=study, framework="torch"))
    if run.status != "succeeded":
        raise RuntimeError(f"Pulver grading failed: {run.path}")
    print(f"BIO_PULVER_VERIFIED {run.run_id} {run.path}", flush=True)


if __name__ == "__main__":
    main()
