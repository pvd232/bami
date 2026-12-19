"""Map the 2016 Dixit GO labels onto a pinned modern ontology and panel."""

import re
from collections import defaultdict
from csv import DictReader, writer
from functools import cache
from io import StringIO

import numpy as np
from viper.config import BuildConfig
from viper.stages import StageContext, build

EXACT_SYNONYM = re.compile(r'^synonym: "((?:\\.|[^"\\])*)" EXACT(?:\s|$)')


def normalize_name(value: str) -> str:
    return " ".join(value.casefold().split())


def parse_ontology(text: str) -> dict[str, dict]:
    """Read only the GO fields needed for exact label resolution and ancestry."""
    terms = {}
    for stanza in text.split("\n[Term]\n")[1:]:
        block = stanza.split("\n[", 1)[0]
        record = {
            "name": "",
            "synonyms": [],
            "parents": [],
            "alt": [],
            "obsolete": False,
            "replacement": [],
        }
        identifier = ""
        for line in block.splitlines():
            if line.startswith("id: GO:"):
                identifier = line[4:].strip()
            elif line.startswith("name: "):
                record["name"] = line[6:]
            elif line.startswith("is_a: GO:"):
                record["parents"].append(line.split()[1])
            elif line.startswith("relationship: part_of GO:"):
                record["parents"].append(line.split()[2])
            elif line.startswith("alt_id: GO:"):
                record["alt"].append(line[8:].strip())
            elif line == "is_obsolete: true":
                record["obsolete"] = True
            elif line.startswith("replaced_by: GO:"):
                record["replacement"].append(line.split()[1])
            else:
                m = EXACT_SYNONYM.match(line)
                if m:
                    record["synonyms"].append(m.group(1).replace(r"\"", '"'))
        if identifier:
            terms[identifier] = record
    if len(terms) < 40000:
        raise ValueError("Unexpected ontology size")
    return terms


@build(config=BuildConfig)
def build_dixit_go_membership(context: StageContext[BuildConfig]) -> None:
    """Resolve all published labels and construct a shared panel membership matrix."""
    with (
        context.input_file("fit").open() as stream,
        np.load(stream, allow_pickle=False) as fit,
    ):
        genes = fit["gene_ids"]
        if fit["programs"].shape != (25, 2000):
            raise ValueError("Expected the 25-program clipping-arm consensus")
    with context.input_file("go_ontology").open() as stream:
        terms = parse_ontology(stream.read().decode("utf-8"))
    active = {key for key, term in terms.items() if not term["obsolete"]}
    aliases = {alt: key for key, term in terms.items() for alt in term["alt"]}
    names = defaultdict(set)
    synonyms = defaultdict(set)
    for key, term in terms.items():
        target = (
            key
            if key in active
            else (
                term["replacement"][0]
                if len(term["replacement"]) == 1 and term["replacement"][0] in active
                else None
            )
        )
        if target is None:
            continue
        names[normalize_name(term["name"])].add(target)
        for label in term["synonyms"]:
            synonyms[normalize_name(label)].add(target)

    @cache
    def ancestors(key: str) -> frozenset[str]:
        result = {key}
        for parent in terms[key]["parents"]:
            if parent in active:
                result.update(ancestors(parent))
        return frozenset(result)

    # Gene-product records are collapsed to gene-level set membership.
    gene_terms = {str(gene): set() for gene in genes}
    returned = set()
    unresolved_ids = set()
    for i in range(27):
        with context.input_file(f"go_annotations_{i:02d}").open() as stream:
            text = stream.read().decode("utf-8")
        reader = DictReader(StringIO(text), delimiter="\t")
        for row in reader:
            gene = row["Gene stable ID"]
            if gene not in gene_terms:
                raise ValueError("Annotation outside the declared panel")
            returned.add(gene)
            raw_id = row["GO term accession"]
            if not raw_id:
                continue
            key = aliases.get(raw_id, raw_id)
            if key not in active and key in terms:
                replacement = terms[key]["replacement"]
                if len(replacement) == 1:
                    key = replacement[0]
            if key in active:
                gene_terms[gene].update(ancestors(key))
            else:
                unresolved_ids.add(raw_id)

    background = np.array([bool(gene_terms[str(gene)]) for gene in genes])
    with context.input_file("dixit").open() as stream:
        table = list(DictReader(StringIO(stream.read().decode("utf-8"))))
    if len(table) != 406:
        raise ValueError("Expected 406 published GO labels")
    states = tuple(f"cluster-{i}" for i in range(9))
    scores = np.array([[float(row[state]) for state in states] for row in table])
    if not np.isfinite(scores).all():
        raise ValueError("Nonfinite Dixit score")
    mapping = []
    candidates = []
    for row in table:
        label = row["go_term"]
        key = normalize_name(label)
        ids = names.get(key, set())
        method = "name_or_replacement"
        if not ids:
            ids = synonyms.get(key, set())
            method = "exact_synonym"
        if len(ids) != 1:
            mapping.append(
                (
                    label,
                    "",
                    "unresolved" if not ids else "ambiguous",
                    0,
                    "|".join(sorted(ids)),
                )
            )
            candidates.append(None)
            continue
        resolved = next(iter(ids))
        mask = np.array([resolved in gene_terms[str(gene)] for gene in genes])
        n = int(mask.sum())
        status = (
            method if min(n, int(background.sum()) - n) >= 5 else "insufficient_members"
        )
        mapping.append((label, resolved, status, n, ""))
        candidates.append(mask if status == method else None)

    # A GO ID contributes at most once to cross-study similarity.
    frequencies = defaultdict(int)
    for _, identifier, status, _, _ in mapping:
        if identifier and status != "insufficient_members":
            frequencies[identifier] += 1
    eligible = []
    for i, record in enumerate(mapping):
        label, identifier, status, count, alternates = record
        if candidates[i] is not None and frequencies[identifier] > 1:
            mapping[i] = (label, identifier, "duplicate_go_id", count, alternates)
        elif candidates[i] is not None:
            eligible.append(i)
    if len(eligible) < 20:
        raise ValueError("Insufficient uniquely mapped terms")

    with context.outputs["term_mapping"].open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        out = writer(stream)
        out.writerow(
            ("dixit_term", "go_id", "status", "panel_members", "ambiguous_ids")
        )
        out.writerows(mapping)
    with context.outputs["go_membership"].open("wb") as stream:
        np.savez(
            stream,
            gene_ids=genes,
            background=background,
            term_labels=np.array([mapping[i][0] for i in eligible]),
            go_ids=np.array([mapping[i][1] for i in eligible]),
            membership=np.stack([candidates[i] for i in eligible]),
            dixit_scores=scores[eligible],
            dixit_states=np.array(states),
            returned_gene_count=len(returned),
            unresolved_annotation_ids=np.array(sorted(unresolved_ids), dtype=str),
        )
