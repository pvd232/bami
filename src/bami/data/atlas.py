from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec, HttpRetrievalPolicy
from viper.outputs import StageOutputs, output
from viper.roles import DataRole

from bami.loaders.path import load

K562_REQUEST: HttpRequestSpec = HttpRequestSpec(
    url="https://ndownloader.figshare.com/files/35773219",
    version="figshare-file-35773219",
    expected_body_sha256=(
        "3e5a63a9e892b21029bb55fca4e12517a"
        "49aad7af6c14133ca63d12cf68c6cee"
    ),
    expected_body_bytes=10_661_879_995,
)

K562_POLICY: HttpRetrievalPolicy = HttpRetrievalPolicy(
    allowed_schemes={"https"},
    allowed_hosts={
        "ndownloader.figshare.com",
        "s3-eu-west-1.amazonaws.com",
    },
    allowed_ports={443},
    max_redirects=2,
    max_body_bytes=K562_REQUEST.expected_body_bytes,
    timeout_seconds=21_600
)

K562_DOWNLOAD: StageDraft = download(
        stage_id="download_k562",
        inputs={"atlas": K562_REQUEST},
        outputs=StageOutputs(
            atlas=output(
                path="k562.h5ad",
                loader=load,                
                data_role=DataRole.TEST
            )
        ),
        policy=K562_POLICY,
    http="aria2"
    )