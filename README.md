# NXOntology data: making ontologies accessible as simple JSON files

[![GitHub Actions CI Build Status](https://img.shields.io/github/actions/workflow/status/dhimmel/nxontology-data/test.yaml?branch=main&label=actions&style=for-the-badge&logo=github&logoColor=white)](https://github.com/dhimmel/nxontology-data/actions)  
[![Software License](https://img.shields.io/github/license/dhimmel/nxontology-data?style=for-the-badge&logo=Apache&logoColor=white)](https://github.com/dhimmel/nxontology-data/blob/main/LICENSE.md)  

This repository imports public ontologies/taxonomies into Python [NXOntology](https://github.com/dhimmel/nxontology) objects
and writes the ontologies in the JSON-based [node-link](https://networkx.org/documentation/stable/reference/readwrite/generated/networkx.readwrite.json_graph.node_link_graph.html) data format.
The goal is to standardize and simplify data access to ontologies.

For ontologies that have been imported into NXOntology and exported to JSON,
see the `output/*` branches on GitHub,
for example [`output/pubchem`](https://github.com/dhimmel/nxontology-data/tree/output/pubchem).

Once you find the ontology you'd like to read,
you can read in Python
(after installing any dependencies like `pip install nxontology "networkx<3.6"`,
since nxontology 0.5.0 cannot read the files below with newer networkx versions):

```py
# URL to the exported dataset.
# Here we read the ChEMBL protein/target classification hierarchy.
url = "https://github.com/dhimmel/nxontology-data/raw/output/pubchem/087_chembl_target_tree.json"
# Versioning with the commit hash is a good idea, since we might change the branch structure where data is stored.
url = "https://github.com/dhimmel/nxontology-data/raw/71cf538dc5c258ada880d58663b0205b7b7f8561/087_chembl_target_tree.json"

# To read as an NXOntology object,
# which encapsulates the networkx graph.
# Will also work for the gzip compressed files.
from nxontology import NXOntology

nxo = NXOntology.read_node_link_json(url)

# To read as a networkx.DiGraph
import requests
from networkx.readwrite.json_graph import node_link_graph

digraph = node_link_graph(requests.get(url).json(), edges="links")
```

or in R:

``` r
url <- "https://github.com/dhimmel/nxontology-data/raw/71cf538dc5c258ada880d58663b0205b7b7f8561/087_chembl_target_tree.json"
json_ont <- jsonlite::read_json(path = url)
digraph <- tidygraph::tbl_graph(
  nodes = dplyr::bind_rows(json_ont$nodes),
  edges = dplyr::bind_rows(json_ont$links),
)
digraph
#> # A tbl_graph: 904 nodes and 889 edges
```

The files above store edges under the `links` key.
Newer exports use the `edges` key instead, including the `output/*` branches once they are next updated.
To read those files, use one of the following:

- an nxontology release newer than 0.5.0, or nxontology 0.5.0 with `networkx>=3.6`
- `edges="edges"` in the call to `node_link_graph`
- `json_ont$edges` in R

Note: There's currently an [open issue](https://github.com/jeroen/jsonlite/issues/414) on reading in `json.gz` files with the R package **jsonlite**. 

## Sources

The data sources that are currently imported are listed below.
Please open an issue if you are interested in contributing support for additional sources.

### EFO

This project converts all three variants of the Experimental Factor Ontology (EFO, EFO OTAR Profile, and EFO OTAR Slim) into NXOntology objects.
See [`nxontology_data/efo`](nxontology_data/efo) for a detailed README.

### HGNC Gene Groups

HGNC (HUGO Gene Nomenclature Committee) maintains a directed acyclic graph of gene groups/families.
See [`nxontology_data/hgnc`](nxontology_data/hgnc) for a detailed README.
Output data is on the [`output/hgnc`](https://github.com/dhimmel/nxontology-data/tree/output/hgnc) branch.

### MeSH

MeSH (Medical Subject Headings) is created by the National Library Medicine and integrated into many projects including PubMed.
See [`nxontology_data/mesh`](nxontology_data/mesh) for a detailed README.
Output data is on the [`output/mesh`](https://github.com/dhimmel/nxontology-data/tree/output/mesh) branch.

### PubChem

We import ontologies from the PubChem Classifications service
(see [browser](https://pubchem.ncbi.nlm.nih.gov/classification/) & [docs](https://pubchem.ncbi.nlm.nih.gov/classification/docs/classification_help.html)).
Most ontologies indexed by this service do not originate with PubChem,
but PubChem provides convenient and standardized bulk access.
Output data is on the [`output/pubchem`](https://github.com/dhimmel/nxontology-data/tree/output/pubchem) branch.

## Development

```shell
# Install the locked environment, which needs a C compiler to build lsm-db
uv sync

# Run tests
uv run pytest

# Set up the git hooks.
# `git commit` will now trigger automatic checks including linting.
uv run prek install

# Run all hooks (CI will also run this).
uv run prek run --all-files

# Build the specific source
uv run nxontology_data hgnc
```

Take care when updating `uv.lock`.
Creating EFO trains the [nxontology-ml](https://github.com/dhimmel/nxontology-ml) disease precision model from scratch,
so new versions of packages like catboost, scikit-learn, numpy, and torch could change the published `disease_precision` values.
To update a single unrelated package, run `uv lock --upgrade-package <name>`.

## License

This source code in this repository is released under an Apache License 2.0 License
(see [LICENSE.md](LICENSE.md)).
Source code refers to the contents of the `main` branch and any other development branches containing code and documentation.

The output branches contain data from external ontologies.
Please refer to each respective ontology for its data license.
If available, we include license information in the graph metadata for each ontology,
but often license information is not supplied in the ontology data we ingest.
Please attribute the source ontology when reusing data obtained from this project,
and as best practice mention that the data was obtained via [NXOntology data](https://github.com/dhimmel/nxontology-data).

Any original data produced by this repository is released under a [CC0 1.0 Universal (CC0 1.0) Public Domain Dedication](https://creativecommons.org/publicdomain/zero/1.0/).
As noted above, the underlying ontology data is not original to this repository and upstream licenses should be consulted.
