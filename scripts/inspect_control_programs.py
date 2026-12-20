r"""Inspect consensus gene programs from a completed control-program fit.

Read the fit produced by scripts/fit_control_programs.py and the panel
produced by scripts/data/select_control_genes.py.

Run from the repository root::

    uv run --locked python scripts/inspect_control_programs.py \
        experiments/fit_control_programs_01m9rgtraka5fyyqpyr3jsb0f2/runs/baseline/01M9RGTRAKA5FYYQPYR3JSB0F2/resolved.yaml \
        experiments/select_control_genes_01m9mvwbavxxa69ja8rm8aqm8p/runs/baseline/01M9MVWBAVXXA69JA8RM8AQM8P/resolved.yaml
"""

from argparse import ArgumentParser

import pandas as pd
from viper import artifact, execution
from viper.authoring import StageDraft, StageInputDraft, plan, stage
from viper.outputs import output
from viper.roles import DataRole
from viper.storage import publication_status

from bami.diagnostics.control_programs import (
    ControlProgramDiagnosticConfig,
    inspect_control_programs,
)


def program_diagnostic_stage(
    fit: StageInputDraft,
    panel: StageInputDraft,
    *,
    top_genes: int = 10,
) -> StageDraft:
    """Bind fitted programs and their gene panel to the diagnostic."""

    return stage(
        inspect_control_programs,
        stage_id="inspect_control_programs",
        config=ControlProgramDiagnosticConfig(top_genes=top_genes),
        inputs={
            "control_programs": fit,
            "control_panel": panel,
        },
        outputs={
            "report": output(
                relative_path="control_program_diagnostics.csv",
                data_role=DataRole.TRAIN,
            ),
        },
    )


# 1. Read the saved fit and control-panel run paths.
parser = ArgumentParser(description="Inspect fitted control programs")
parser.add_argument("fit_run")
parser.add_argument("control_panel_run")
parser.add_argument("--top", type=int, default=10)
args = parser.parse_args()


# 2. Bind the two saved artifacts to the diagnostic stage.
diagnostic = program_diagnostic_stage(
    artifact(args.fit_run),
    artifact(args.control_panel_run),
    top_genes=args.top,
)


# 3. Execute the diagnostic with NumPy reproducibility controls.
result = execution.run(plan=plan(stage=diagnostic, framework="numpy"))


# 4. Wait for VIPER to publish the diagnostic report.
if result.publication_path is not None:
    publication = publication_status(result.publication_path)

    if publication.status != "complete":
        raise RuntimeError(f"Publication failed: {publication.error}")


# 5. Read and display the saved report.
with result.output.open() as stream:
    table = pd.read_csv(stream)

print(
    table.to_string(
        index=False,
        formatters={
            "restart_coverage": "{:.1%}".format,
            "mean_cosine": "{:.4f}".format,
        },
    )
)

print()
print(result.path)
