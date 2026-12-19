"""Map atlas intervention labels to HGNC identities and save the catalog.

The catalog retains original atlas gene symbols and Ensembl IDs, resolved
HGNC identities, and the UniProt protein accessions needed to construct
the annotation prior. The explicit reconciliation policy covers historical
and conflicting Ensembl identifiers.

The response and annotation run references come from
reports/hopfield-inputs-2026-12-19/README.md.

Run from the repository root::

    uv run python scripts/data/build_gene_catalog.py \
        experiments/register_response_sources_01ma7bhknkkqjr1fbtfwgsft2h/runs/baseline/01MA7BHKNKKQJR1FBTFWGSFT2H/resolved.yaml \
        experiments/import_annotation_sources_01ma7b7xbehp8s2b1dkwgaytmb/runs/baseline/01MA7B7XBEHP8S2B1DKWGAYTMB/resolved.yaml
"""

from argparse import ArgumentParser

from viper import artifact, execution
from viper.authoring import input, plan, stage
from viper.outputs import output
from viper.roles import DataRole

from bami.data.gene_catalog import GeneCatalogConfig, build_gene_catalog

# 1. Read the saved run references for the atlas and HGNC source.
parser = ArgumentParser(description="Resolve intervention gene identities")
parser.add_argument("atlas_run")
parser.add_argument("annotation_run")
args = parser.parse_args()

# 2. Bind the exact saved artifacts and the reviewed exception file.
catalog = stage(
    build_gene_catalog,
    stage_id="build_gene_catalog",
    config=GeneCatalogConfig(),
    inputs={
        "slim_atlas": artifact(args.atlas_run, "slim_atlas"),
        "hgnc_complete_set": artifact(args.annotation_run, "hgnc_complete_set"),
        "identity_exceptions": input(
            "identity_exceptions",
            path="config/gene_identity_exceptions.json",
            data_role=DataRole.TRAIN,
        ),
    },
    outputs={
        "gene_catalog": output(
            relative_path="gene_catalog.json",
            data_role=DataRole.TRAIN,
        )
    },
)

# 3. Run the identity resolver and print the saved catalog run path.
result = execution.run(plan=plan(stage=catalog, framework="numpy"))
print(result.path)
