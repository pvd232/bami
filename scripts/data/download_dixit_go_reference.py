"""Retrieve exact external GO reference bytes before any transformation."""

from pathlib import Path

from viper import execution
from viper.authoring import plan

from bami.data.dixit_go_reference import dixit_go_download

stage = dixit_go_download(
    Path("inputs/factorial_remove_clip_candidates.npz"),
    Path("config/dixit_go_pins.json"),
)
result = execution.run(plan(stage=stage, output="go_ontology", framework="numpy"))
print(result.path)
print("RUN_ID:", result.run_id)
