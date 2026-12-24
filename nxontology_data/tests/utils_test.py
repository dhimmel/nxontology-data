import gzip
import json
from pathlib import Path

import pytest
import rdflib
from nxontology import NXOntology
from nxontology_ml.utils import ROOT_DIR

from nxontology_data.utils import (
    get_output_dir,
    normalize_parsed_curie,
    sparql_results_to_df,
    write_ontology,
)


def test_get_output_dir() -> None:
    output_dir = get_output_dir()
    root = output_dir.parent
    # file that should only exist in root directory
    assert root.joinpath("pyproject.toml").exists()


def test_write_ontology(tmp_path: Path) -> None:
    """Published JSON files must keep the same keys, since consumers parse them directly."""
    nxo: NXOntology[str] = NXOntology()
    nxo.graph.graph["name"] = "test"
    nxo.add_node("parent", label="Parent")
    nxo.add_node("child")
    nxo.add_edge("parent", "child")
    path = write_ontology(nxo, tmp_path)
    assert path.name == "test.json"
    data = json.loads(path.read_text())
    # the graph attributes also include the nxontology version and creation time
    assert data.pop("graph")["name"] == "test"
    assert data == {
        "directed": True,
        "multigraph": False,
        "nodes": [{"label": "Parent", "id": "parent"}, {"id": "child"}],
        "edges": [{"source": "parent", "target": "child"}],
    }


def test_write_ontology_compressed(tmp_path: Path) -> None:
    nxo: NXOntology[str] = NXOntology()
    nxo.graph.graph["name"] = "test"
    nxo.add_node("parent")
    path = write_ontology(nxo, tmp_path, compression_threshold_mb=0)
    assert path.name == "test.json.gz"
    data = json.loads(gzip.decompress(path.read_bytes()))
    assert data["nodes"] == [{"id": "parent"}]


def test_write_ontology_rejects_cycles(tmp_path: Path) -> None:
    nxo: NXOntology[str] = NXOntology()
    nxo.graph.graph["name"] = "test"
    nxo.graph.add_edges_from([("a", "b"), ("b", "a")])
    with pytest.raises(ValueError, match="directed acyclic graph"):
        write_ontology(nxo, tmp_path)


@pytest.fixture
def rdflib_foaf_graph() -> rdflib.Graph:
    """
    FOAF (Friend of a Friend) testing graph from rdflib.
    """
    graph = rdflib.Graph()
    graph.parse(
        source="https://github.com/RDFLib/rdflib/raw/56dc4207ce6e7b11ed7b45fb4fd4020ba548e718/examples/foaf.n3",
        format="n3",
    )
    return graph


_foaf_sparql = """\
SELECT
  ?subject
  ?subject_is_tim
  (COUNT(*) AS ?n_triples)
  (MIN(?predicate) AS ?sample_predicate)
  (SAMPLE(?missing) AS ?missing)
WHERE {
  ?subject ?predicate ?object.
  BIND(?subject = <http://www.w3.org/People/Berners-Lee/card#i> AS ?subject_is_tim)
  OPTIONAL {?subject <this_predicate_does_not_exist> ?missing .}
}
GROUP BY ?subject ?subject_is_tim
ORDER BY DESC(?n_triples) ?subject
LIMIT 10
"""


def test_sparql_results_to_df(rdflib_foaf_graph: rdflib.Graph) -> None:
    results = rdflib_foaf_graph.query(_foaf_sparql)
    df = sparql_results_to_df(results)
    assert len(df) == 10
    # test column values (no ? prefix), type (as strings), and order
    assert list(df.columns) == [
        "subject",
        "subject_is_tim",
        "n_triples",
        "sample_predicate",
        "missing",
    ]
    first_row = next(df.itertuples())
    # test value of subject, ensuring type conversion to str
    assert first_row.subject == "http://www.w3.org/People/Berners-Lee/card#i"
    # test value of subject_is_tim, ensuring type conversion to bool
    assert first_row.subject_is_tim is True
    # test value of n_triples, ensuring type conversion to int
    assert first_row.n_triples == 61
    # test value of sample_predicate, ensuring type conversion to str
    assert (
        first_row.sample_predicate == "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    )
    # test value of missing, ensuring it's None
    assert first_row.missing is None


def test_nxontology_ml_training_labels_installed() -> None:
    """The EFO export trains on labels that nxontology-ml reads from its install location."""
    path = ROOT_DIR / "data/efo_otar_slim_v3.43.0_rs_classification.tsv"
    assert path.is_file()


@pytest.mark.parametrize("prefix", ["Orphanet", "ORPHA", "orphanet.ordo"])
def test_normalize_parsed_curie_orphanet(prefix: str) -> None:
    assert normalize_parsed_curie(prefix, "289656") == "ORPHA:289656"
