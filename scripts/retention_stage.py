"""Record the two synthetic retention calculations in a declared VIPER stage."""

import json
from fractions import Fraction

import numpy as np
from viper import execution, metrics
from viper.authoring import input, plan, stage
from viper.config import BuildConfig
from viper.outputs import output
from viper.roles import DataRole
from viper.stages import StageContext, build

from bami.diagnostics.cell_retention import cell_retention
from bami.diagnostics.population_rate import population_rate


@build(config=BuildConfig)
def measure_retention(context: StageContext[BuildConfig]) -> None:
    cells = json.loads(context.input_file("cells").read_bytes())
    controls = np.array(cells["controls"], dtype=bool)
    passed = np.array(cells["passed"], dtype=bool)
    try:
        context.metrics[population_rate].log(2 / 3)
    except metrics.MetricError:
        pass
    else:
        raise AssertionError("a logged value bypassed the proof-bound calculation")
    selection = context.evaluate(
        cell_retention, controls, passed, epoch=1, step=2, require_certified=True
    )
    kept = int(np.count_nonzero((~controls) | passed))
    rate = context.evaluate(
        population_rate,
        kept,
        int(controls.size),
        epoch=1,
        step=3,
        require_certified=True,
    )
    assert selection.exact("retention") == rate.exact("value") == Fraction(2, 3)
    context.outputs["references"].write_text(
        json.dumps([selection.ref.digest, rate.ref.digest])
    )


if __name__ == "__main__":
    task = stage(
        measure_retention,
        stage_id="select_cells",
        file_access="declared",
        inputs=(input("cells", path="cells.json", data_role=DataRole.TRAIN),),
        outputs={
            "references": output(relative_path="claims.json", data_role=DataRole.TRAIN)
        },
        computations=(cell_retention, population_rate),
    )
    run = execution.run(plan(stage=task, framework="numpy"))
    assert run.status == "succeeded", str(run.latest_attempt)[-3500:]
