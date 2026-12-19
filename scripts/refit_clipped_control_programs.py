"""Publish the winning clip-arm consensus and refitted cell usage.

Run from the repository root on CUDA with the original pinned expression and
nuisance inputs present: uv run --locked python scripts/refit_clipped_control_programs.py
"""

from hashlib import file_digest
from pathlib import Path

import torch
from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.references import RunFile
from viper.roles import DataRole
from viper.runtime import CUDAComputeSpec
from viper.storage import publication_status

from bami.data.control_programs import ControlProgramFitConfig
from bami.data.refit_control_programs import refit_clipped_control_programs

# 1. Select the exact published factorial run, independent of local catalog state.
source = RunFile.model_validate({
    "kind": "resolved_run", "sha256": "63b79573875ac27c3672b5cd2ec45210d4ccaab957b9ab1b6874060a2ccad8f4", "bytes": 953,
    "stored_at": {"path": "experiments/control_preprocessing_factorial/runs/paired/01MA6FWJRNNB73PBVV64BGYM6B/resolved.yaml",
        "snapshot": {"kind": "local", "workspace": "/home/machina/projects/bami", "store": ".viper/store", "commit": "97fe182f7a063f473005a483b22cf39d83872b54f7692b1e50eea82373d7bff1"}},
})
candidates = artifact(source, "candidates", stage="fit_remove_intercept_clip")

# 2. Verify that the two original preparation payloads match the factorial arm.
inputs = {"candidates": candidates}
for name, digest in (
    ("control_expression", "fedcb553c21fef4fd3e14f48425fd16eadaad353c6437b24d625fb1249d4926a"),
    ("control_nuisance_variables", "dc525d1a378147b310ca1b109be0cf11584540cbd9312cd95868a3c7796884b4"),
):
    path = Path("inputs") / f"{name}.npz"
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Preparation payload differs: {path}")
    inputs[name] = input(name, path=str(path), data_role=DataRole.TRAIN)

# 3. Run the fixed-center fit and publish the control-program archive.
fit = stage(refit_clipped_control_programs, stage_id="refit_clipped_control_programs",
    config=ControlProgramFitConfig(), inputs=inputs,
    outputs={"control_programs": output(relative_path="control_programs.npz", data_role=DataRole.TRAIN)}, reuse="never")
result = execution.run(plan(stage=fit, seed=9, framework="torch",
    compute=CUDAComputeSpec(model=torch.cuda.get_device_name(0), count=1), reproducibility="reproducible"))
if result.publication_path is None:
    raise RuntimeError("Missing publication record")
publication = publication_status(result.publication_path, wait=True)
if publication.status != "complete":
    raise RuntimeError(publication.error)
print("Run ID:", result.run_id)
print("Run:", result.path)
