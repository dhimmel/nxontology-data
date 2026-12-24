import functools
import gzip
import json
import logging
import sys
from pathlib import Path
from typing import Any

import bioregistry
import fsspec
import networkx as nx
import pandas as pd
import rdflib
from networkx.readwrite.json_graph import node_link_data, node_link_graph
from nxontology import NXOntology
from rdflib.query import Result, ResultRow
from rdflib.term import BNode, Identifier, Literal, URIRef

logger = logging.getLogger(__name__)


def get_output_dir() -> Path:
    """Local output directory in this repository."""
    return Path(__file__).parent.parent.joinpath("output")


def get_source_output_dir(source: str) -> Path:
    output_dir = get_output_dir().joinpath(source)
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def write_ontology(
    nxo: NXOntology[Any], output_dir: Path, compression_threshold_mb: float = 10.0
) -> Path:
    # Set the key explicitly because networkx before 3.6 defaults to "links".
    data = node_link_data(nxo.graph, edges="edges")
    json_bytes = json.dumps(data, indent=2, ensure_ascii=False).encode()
    json_size_mb = sys.getsizeof(json_bytes) / 1_000_000
    path = output_dir.joinpath(f"{nxo.name}.json")
    if json_size_mb > compression_threshold_mb:
        json_bytes = gzip.compress(json_bytes, mtime=0)
        path = path.with_name(f"{path.name}.gz")
        logger.info(
            f"{path.name}: gzip reduced size from {json_size_mb:.1f} to {sys.getsizeof(json_bytes) / 1_000_000:.1f} MB"
        )
    path.write_bytes(json_bytes)
    logger.info(f"Wrote ontology to {path}")
    # ensure JSON is valid and check_is_dag
    # nxontology 0.5 with networkx before 3.6 cannot read the "edges" key itself
    with fsspec.open(path.as_posix(), "rt", compression="infer") as read_file:
        written = json.load(read_file)
    digraph = node_link_graph(written, directed=True, multigraph=False, edges="edges")
    assert isinstance(digraph, nx.DiGraph)
    NXOntology(digraph)
    return path


def write_dataframe(df: pd.DataFrame, path: Path) -> None:
    df.to_json(
        path,
        orient="records",
        compression={"method": "gzip", "mtime": 0},
        indent=2,
        date_format="iso",
    )


@functools.cache
def _cached_rdf_query(rdf: rdflib.Graph, query: str) -> Result:
    result: Result = rdf.query(query)
    return result


def clear_rdf_query_cache() -> None:
    """Release cached query results and the graphs they belong to."""
    _cached_rdf_query.cache_clear()


def query_rdf(rdf: rdflib.Graph, query: str, cache: bool = False) -> pd.DataFrame:
    """
    Run a SPARQL query, returning the results as a new pandas.DataFrame.
    Enable cache to only execute the query once per graph.
    """
    results = _cached_rdf_query(rdf, query) if cache else rdf.query(query)
    return sparql_results_to_df(results)


def _to_python(term: Identifier | None) -> Any:
    if term is None:
        return None
    assert isinstance(term, Literal | URIRef | BNode)
    return term.toPython()


def sparql_results_to_df(results: Result) -> pd.DataFrame:
    """
    Export results from an rdflib SPARQL query into a `pandas.DataFrame`,
    using Python types. See https://github.com/RDFLib/rdflib/issues/1179
    and https://github.com/RDFLib/sparqlwrapper/issues/205.
    """
    assert results.vars is not None  # set for SELECT queries
    rows = []
    for row in results:
        assert isinstance(row, ResultRow)
        rows.append([_to_python(x) for x in row])
    df = pd.DataFrame()
    for i, var in enumerate(results.vars):
        values = [row[i] for row in rows]
        # keep missing text as None, instead of the NaN that pandas 3 string columns use
        dtype = object if any(isinstance(x, str) for x in values) else None
        df[str(var)] = pd.Series(values, dtype=dtype)
    return df


def normalize_parsed_curie(
    xref_prefix: str, xref_accession: str, collapse_orphanet: bool = True
) -> str | None:
    """
    Normalize a parsed CURIE according to Bioregistry.
    Return a string using preferred prefix capitalization.
    https://github.com/biopragmatics/bioregistry/issues/790
    """
    prefix, accession = bioregistry.normalize_parsed_curie(
        xref_prefix, xref_accession, use_preferred=True
    )
    if prefix is None or accession is None:
        return None
    if prefix == "ORPHA":
        # Bioregistry renamed orphanet to ORPHA. Keep the original prefix,
        # which existing outputs and the nxontology-ml features use.
        prefix = "orphanet"
    if collapse_orphanet and prefix.lower() == "orphanet.ordo":
        # In EFO, all orphanet.ordo terms existed in orphanet.
        # The consistency of using a single prefix will help with mapping.
        # https://github.com/biopragmatics/bioregistry/issues/187#issuecomment-1706308305
        prefix = "Orphanet"
    return f"{prefix}:{accession}"
