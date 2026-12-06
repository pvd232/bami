from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec
from viper.outputs import output
from viper.roles import DataRole

from bami.loaders.file import load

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
