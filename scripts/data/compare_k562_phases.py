from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.k562_phase_enrichment import compare_k562_phases

comparison = stage(
    compare_k562_phases,
    stage_id="compare_k562_phases",
    inputs=(
        input(
            "fit",
            path="inputs/control_programs.npz",
            data_role=DataRole.TRAIN,
        ),
        input(
            "pulver",
            source=artifact(
                "01MA72YCZN6V2CNRS3D94BF8WD",
                "pulver_rhythmicity",
            ),
        ),
    ),
    outputs={
        "phase_enrichment": output(
            relative_path="phase_enrichment.csv",
            data_role=DataRole.BENCHMARK,
        ),
    },
)

result = execution.run(
    plan(
        stage=comparison,
        output="phase_enrichment",
        framework="numpy",
    )
)

print(result.path)
