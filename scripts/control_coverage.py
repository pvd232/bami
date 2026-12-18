"""Run the pinned restart analysis and build the paper from its verified results.

From the BAMI root, restore control_programs.npz from the archived output of
fit_control_programs in run 01M9T4BSFRVMK5YZMV0935DDT6 into inputs/. Then run
    uv run --locked python scripts/control_coverage.py
To replay the paper with the run ID printed by the first command, run
    uv run --locked python scripts/control_coverage.py --run "$RUN_ID" --check
"""

import argparse
import json
from fractions import Fraction
from pathlib import Path

from viper import api, artifact, execution, metrics, publication
from viper.authoring import experiment, input, plan, replicate, stage, variant
from viper.ontology import ArtifactRef
from viper.outputs import output
from viper.roles import DataRole

from bami.diagnostics.restart_coverage import (
    FIT_RUN,
    FIT_SHA256,
    RESTARTS,
    complete_programs,
    complete_share,
    count_restarts,
    coverage_from_fit,
    mean_coverage,
    retained_programs,
    summarize_restarts,
)

FIT = Path("inputs/control_programs.npz")
PAPER = Path("paper/latex/main.tex")


def run_analysis(*, experiment_id: str = "control_recurrence") -> str:
    """Record counts, then measure coverage using those exact occurrences."""
    # 1. The fit stores one cluster label per candidate within each restart.
    counts = stage(
        count_restarts,
        stage_id="count_restarts",
        inputs=(input("fit", path=FIT.as_posix(), data_role=DataRole.TRAIN),),
        outputs={
            "counts": output(relative_path="counts.json", data_role=DataRole.TRAIN)
        },
        computations=(retained_programs, complete_programs),
        file_access="declared",
        reuse="never",
    )
    # 2. The diagnostic selects the original results via the counts input.
    summary = stage(
        summarize_restarts,
        stage_id="summarize_restarts",
        inputs=(counts.outputs["counts"],),
        outputs={
            "summary": output(relative_path="summary.json", data_role=DataRole.TRAIN)
        },
        computations=(complete_share, mean_coverage),
        file_access="declared",
        reuse="never",
    )
    study = experiment(
        experiment_id=experiment_id,
        variants=(
            variant(
                "baseline",
                stages=(counts, summary),
                estimator=summary.outputs["summary"],
            ),
        ),
        replicates=(replicate(seed=0),),
    )
    run = execution.run(plan(experiment=study, framework="numpy"))
    print(f"Run {run.run_id}", flush=True)
    return run.run_id


def paper_for_run(run: str) -> publication.Paper:
    """Check the four cited outcomes against the archived assignments."""
    # 3. Independently count distinct restarts for each retained cluster.
    report = json.loads(
        artifact(run, "summary", stage="summarize_restarts").read_bytes()
    )
    if (report["fit_run"], report["fit_sha256"]) != (FIT_RUN, FIT_SHA256):
        raise ValueError("summary belongs to a different control fit")
    counts = coverage_from_fit(FIT.read_bytes())
    total = len(counts)
    complete = counts.count(RESTARTS)
    bindings = (
        ("RetainedPrograms", "retained", retained_programs, total, None),
        ("CompletePrograms", "complete", complete_programs, complete, None),
        ("CompleteShare", "share", complete_share, Fraction(complete, total), ".1%"),
        (
            "MeanCoverage",
            "mean",
            mean_coverage,
            Fraction(sum(counts), total * RESTARTS),
            ".1%",
        ),
    )
    # 4. Pin each LaTeX command to one result of this run. Paper replays the proofs.
    graph = api.lineage(run=run)
    nodes = {
        node.citation.digest: node.node_id
        for node in graph.nodes
        if node.kind == "metric_result" and node.citation is not None
    }
    if set(nodes) != {report[key] for _, key, *_ in bindings} or len(nodes) != 4:
        raise ValueError("paper requires exactly the four original measurements")
    edges = {
        (edge.source, edge.target, edge.field, edge.argument)
        for edge in graph.edges
        if edge.relation == "consumes" and edge.field is not None
    }
    if edges != {
        (nodes[report[parent]], nodes[report[child]], "value", argument)
        for parent, child, argument in (
            ("retained", "complete", "total"),
            ("retained", "share", "total"),
            ("complete", "share", "kept"),
            ("retained", "mean", "programs"),
        )
    }:
        raise ValueError("coverage results cite different counts")
    paper = publication.Paper(PAPER)
    for command, key, computation, expected, style in bindings:
        result = metrics.load(ArtifactRef(digest=report[key]))
        if result.exact("value") != expected:
            raise ValueError(f"{command} differs from the archived fit or run")
        paper.bind(command, computation=computation, result=result, format=style)
    return paper


def main() -> None:
    """Build the PDF and receipt, or verify the existing paper without writing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check and not args.run:
        parser.error("--check requires --run")
    metrics.compile_many(
        retained_programs, complete_programs, complete_share, mean_coverage
    )
    paper = paper_for_run(args.run or run_analysis())
    if not args.check:
        paper.build()
    print("Verified", paper.verify())


if __name__ == "__main__":
    main()
