"""Define the K562 atlas source and control-cell convention."""

import numpy as np
from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec
from viper.outputs import output
from viper.roles import DataRole

from bami.data.fast_h5ad import FastH5ADLoader
from bami.loaders.file import load


def control_mask(atlas: FastH5ADLoader) -> np.ndarray:
    """Identify non-targeting cells in atlas row order."""
    return atlas.read_obs_column("gene") == "non-targeting"


K562_REQUEST: HttpRequestSpec = HttpRequestSpec(
    url="https://ndownloader.figshare.com/files/35773219",
    version="figshare-file-35773219",
)


K562_DOWNLOAD: StageDraft = download(
    stage_id="download_k562",
    inputs={"atlas": K562_REQUEST},
    outputs={"atlas": output(path="k562.h5ad", loader=load, data_role=DataRole.TRAIN)},
    http="aria2",
)
