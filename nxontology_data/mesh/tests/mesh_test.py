import pathlib
import shutil

import fsspec
import networkx as nx
import pandas as pd
import pytest
import rdflib
from nxontology import NXOntology

from nxontology_data.mesh.mesh import MeshLoader

test_data_dir = pathlib.Path(__file__).parent.joinpath("rdf-2020-subset")


def get_testing_mesh_rdf() -> rdflib.Graph:
    return MeshLoader._read_mesh_rdf(test_data_dir.as_posix(), "mesh2020-subset.nt")


@pytest.fixture
def rdf() -> rdflib.Graph:
    return get_testing_mesh_rdf()


def test_get_mesh_rdf(rdf: rdflib.Graph) -> None:
    assert "meshv" in dict(rdf.namespaces())


def test_create_nxo(rdf: rdflib.Graph) -> None:
    nxo, _id_df = MeshLoader.create_nxo(rdf, year_yyyy="2020")
    assert nxo.graph.nodes["C000598941"]["mesh_label"] == "Keratoactinomycosis"
    assert nxo.graph.nodes["C000598941"]["mesh_class"] == "SCR_Disease"
    assert (
        nxo.graph.nodes["C000598941"]["mesh_uri"]
        == "http://id.nlm.nih.gov/mesh/2020/C000598941"
    )
    assert nxo.graph.nodes["C000598941"]["mesh_id"] == "C000598941"
    path = pathlib.Path(__file__).parent.joinpath("rdf-2020-subset/nxo-node-link.json")
    # uncomment to regenerate nxo-node-link.json
    # nxo.write_node_link_json(path.as_posix())
    expected: NXOntology[str] = NXOntology.read_node_link_json(path.as_posix())
    assert nx.is_isomorphic(nxo.graph, expected.graph)


def test_create_nxo_2027_dates(tmp_path: pathlib.Path) -> None:
    """MeSH 2027 renamed two date properties and limited dateCreated to terms."""
    text = test_data_dir.joinpath("mesh2020-subset.nt").read_text()
    text = text.replace("vocab#dateRevised>", "vocab#lastUpdated>")
    text = text.replace("vocab#dateEstablished>", "vocab#dateIntroduced>")
    text = "".join(
        line for line in text.splitlines(keepends=True) if "#dateCreated>" not in line
    )
    tmp_path.joinpath("mesh2027-subset.nt").write_text(text)
    shutil.copy(test_data_dir.joinpath("vocabulary_1.0.0.ttl"), tmp_path)
    rdf = MeshLoader._read_mesh_rdf(tmp_path.as_posix(), "mesh2027-subset.nt")
    nxo, _id_df = MeshLoader.create_nxo(rdf, year_yyyy="2027")
    old_nxo, _id_df = MeshLoader.create_nxo(get_testing_mesh_rdf(), year_yyyy="2020")
    assert set(nxo.graph) == set(old_nxo.graph)
    for node, data in old_nxo.graph.nodes(data=True):
        assert nxo.graph.nodes[node] == {**data, "mesh_date_created": None}


def test_check_node_attrs() -> None:
    node_df = pd.DataFrame(
        {"mesh_date_created": [None, None], "mesh_date_revised": ["2020-01-01", None]}
    )
    MeshLoader._check_node_attrs(node_df)
    with pytest.raises(ValueError, match="mesh_date_revised"):
        MeshLoader._check_node_attrs(node_df.assign(mesh_date_revised=None))


def test_create_vocab_digraph(rdf: rdflib.Graph) -> None:
    vocab_nxo = MeshLoader.create_vocab_digraph(rdf)
    assert isinstance(vocab_nxo, nx.DiGraph)
    assert vocab_nxo.number_of_nodes() == 18


def create_testing_nt(full_nxo: NXOntology[str], full_nt_path: str) -> None:
    """
    Regenerate testing mesh2020-subset.nt from full mesh release.
    """
    source_mesh_id = "C000598941"
    nodes = full_nxo.node_info(source_mesh_id).ancestors
    with (
        fsspec.open(full_nt_path, "rt", compression="infer") as rf,
        test_data_dir.joinpath("mesh2020-subset.nt").open("w") as wf,
    ):
        for line in rf:
            for node in nodes:
                if f"/{node}>" in line:
                    wf.write(line)
