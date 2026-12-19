"""Extract published K562 reference tables from their original workbooks."""

from csv import writer

from openpyxl import Workbook, load_workbook
from viper.config import BuildConfig
from viper.stages import StageContext, build

"""Extract published K562 reference tables from their original workbooks."""

def _dixit_rows(workbook: Workbook) -> list[tuple[object, ...]]:
    """Preserve the published signed GO enrichment scores."""

    # Each row represents a GO term; each of the nine
    # remaining columns represents a published cell state.
    rows = list(workbook["K562"].values)
    clusters = tuple(f"cluster-{i}" for i in range(9))

    if len(rows) != 407 or rows[0][1:] != clusters:
        raise ValueError("Unexpected Dixit K562 table")

    return [("go_term", *clusters), *rows[1:]]


def _pulver_rows(workbook: Workbook) -> list[tuple[object, ...]]:
    """Extract unique gene records and classify published rhythmicity."""

    rows = iter(workbook["TableSupp_cosinor"].values)

    # Select the gene identifiers, fitted rhythmicity parameters,
    # statistical significance, and assigned cell-cycle phase.
    columns = (
        "ensembl",
        "symbol",
        "mesor",
        "amplitude",
        "acrophase",
        "pvalue",
        "padj",
        "phase_assigned",
    )

    if next(rows)[4:12] != columns:
        raise ValueError("Unexpected Pulver cosinor table")

    result: list[tuple[object, ...]] = [(*columns, "rhythmic")]
    seen: set[str] = set()
    significant = 0

    for row in rows:
        record = row[4:12]
        gene_id = record[0]

        if not isinstance(gene_id, str) or gene_id in seen:
            raise ValueError("Invalid or duplicate Ensembl gene")

        # Some published adjusted p-values occupy Excel text cells.
        raw_padj = record[6]

        if not isinstance(raw_padj, (int, float, str)):
            raise TypeError("Invalid adjusted p-value")

        padj = float(raw_padj)

        if not 0 <= padj <= 1:
            raise ValueError("Invalid adjusted p-value")

        seen.add(gene_id)

        # Apply the paper's published rhythmicity criterion.
        rhythmic = padj < 0.05
        significant += int(rhythmic)

        result.append((*record[:6], padj, record[7], rhythmic))

    # Verify agreement with the published study population.
    if len(seen) != 13_749 or significant != 4_894:
        raise ValueError("Unexpected Pulver gene or rhythmicity count")

    return result


@build(config=BuildConfig)
def build_k562_reference_tables(
    context: StageContext[BuildConfig],
) -> None:
    """Transform authenticated source workbooks into reference CSV files."""

    # 1. Extract Dixit's published GO enrichment matrix.
    with context.input_file("dixit_states").open() as source:
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            dixit = _dixit_rows(workbook)
        finally:
            workbook.close()

    # 2. Extract Pulver's gene-level cell-cycle measurements.
    with context.input_file("pulver_chronogram").open() as source:
        workbook = load_workbook(source, read_only=True, data_only=True)
        try:
            pulver = _pulver_rows(workbook)
        finally:
            workbook.close()

    # 3. Publish both derived tables as independent benchmark artifacts.
    with context.outputs["dixit_enrichment"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer(stream).writerows(dixit)

    with context.outputs["pulver_rhythmicity"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer(stream).writerows(pulver)
