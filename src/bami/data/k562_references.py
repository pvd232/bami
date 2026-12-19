"""Declare published K562 transcriptional reference datasets."""

from viper.authoring import StageDraft, download
from viper.http import HttpRequestSpec
from viper.outputs import output
from viper.roles import DataRole

# 1. Dixit et al. (2016), Cell.
# Supplementary Table S2 contains the published GO enrichment
# results for nine genetically unperturbed K562 cell states.
# DOI: 10.1016/j.cell.2016.11.038

DIXIT_STATES_REQUEST = HttpRequestSpec(
    url=("https://ars.els-cdn.com/content/image/1-s2.0-S0092867416316105-mmc2.xlsx"),
    headers={
        "user-agent": "BAMI/0.1 (research reference download; HTTPX)",
    },
    version="doi:10.1016/j.cell.2016.11.038:table-s2",
    expected_body_bytes=99_306,
    expected_body_sha256=(
        "73bed97a50ca64eeee421afffdfb60ff1e3a772d34d0de759901f4d6c0d935f9"
    ),
)


# 2. Pulver et al. (2025), Cell Genomics.
# Supplementary Table S1 identifies rhythmic genes and their
# phases of peak expression from independently measured K562 cells.
# DOI: 10.1016/j.xgen.2025.100923

PULVER_CHRONOGRAM_REQUEST = HttpRequestSpec(
    url=("https://ars.els-cdn.com/content/image/1-s2.0-S2666979X2500179X-mmc2.xlsx"),
    headers={
        "user-agent": "BAMI/0.1 (research reference download; HTTPX)",
    },
    version="doi:10.1016/j.xgen.2025.100923:table-s1",
    expected_body_bytes=30_438_937,
    expected_body_sha256=(
        "9809c90e686fbde1083abfc5643288a3848a652392c8cffbe80c5f640f4124b1d"
    ),
)


# 3. Preserve both original workbooks as independent benchmark
# artifacts. The subsequent build stage will produce standardized
# reference signatures from these immutable source files.

K562_REFERENCE_DOWNLOAD: StageDraft = download(
    stage_id="download_k562_reference_programs",
    inputs={
        "dixit_states": DIXIT_STATES_REQUEST,
        "pulver_chronogram": PULVER_CHRONOGRAM_REQUEST,
    },
    outputs={
        "dixit_states": output(
            relative_path="dixit_2016_table_s2.xlsx",
            data_role=DataRole.BENCHMARK,
        ),
        "pulver_chronogram": output(
            relative_path="pulver_2025_table_s1.xlsx",
            data_role=DataRole.BENCHMARK,
        ),
    },
    http="httpx",
)