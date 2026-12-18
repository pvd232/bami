"""Declare the GEARS K562 reference download."""

from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec
from viper.outputs import output
from viper.roles import DataRole

GEARS_K562_REQUEST = HttpRequestSpec(
    url="https://dataverse.harvard.edu/api/access/datafile/7458695",
    version="harvard-dataverse-file-7458695",
    expected_body_bytes=669_703_049,
    expected_body_sha256="e769c89aa876061fdb3ac02a8de274f19a741a4f95decf14a52fd621d1eea319",
)

GEARS_K562_DOWNLOAD: StageDraft = download(
    stage_id="download_gears_k562",
    inputs={"gears_archive": GEARS_K562_REQUEST},
    outputs={
        "gears_archive": output(
            relative_path="replogle_k562_essential.zip",
            data_role=DataRole.TRAIN,
        )
    },
    http="aria2",
)
