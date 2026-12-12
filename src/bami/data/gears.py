"""Declare the GEARS K562 reference download."""

from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec
from viper.outputs import output
from viper.roles import DataRole

from bami.loaders.file import load

GEARS_K562_REQUEST = HttpRequestSpec(
    url="https://dataverse.harvard.edu/api/access/datafile/7458695",
    version="harvard-dataverse-file-7458695",
)

GEARS_K562_DOWNLOAD: StageDraft = download(
    stage_id="download_gears_k562",
    inputs={"gears_archive": GEARS_K562_REQUEST},
    outputs={
        "gears_archive": output(
            path="replogle_k562_essential.zip",
            loader=load,
            data_role=DataRole.TRAIN,
        )
    },
    http="aria2",
)
