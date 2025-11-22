import json
import os
from typing import List
import networkx as nx
import ollama
import pandas as pd
from click import Tuple
from rdflib import Graph, RDFS, SKOS
from definitions import ONTOLOGY_DIR, RESOURCE_DIR
import matplotlib.pyplot as plt

from resources import ontology_schemas


def plot_graph(G: nx.Graph):
    # fig = plt.figure("", figsize=(10, 8))
    # axgrid = fig.add_gridspec(4, 4)
    # ax0 = fig.add_subplot(axgrid[0:3, :])
    # pos = nx.multipartite_layout(G)
    nx.draw(G)
    # nx.draw_networkx(G, ax=ax0, pos=pos, node_size=20)
    # ax0.set_title("Ontology View")
    # ax0.set_axis_off()
    plt.show()


def run_nx_graph(nodes, edges):
    G = nx.Graph()
    G.add_nodes_from(nodes)
    G.add_edges_from(edges)
    # plot_graph(G)


def get_label_approximate_graph(g:Graph):
    nodes = set()
    edges = []
    blank_nodes = 0
    labeled_nodes = 0
    for subj, pred, obj in g:
        node_label = g.value(subject=subj, predicate=RDFS.label)
        parent =  g.value(subject=subj, predicate=RDFS.subClassOf)
        parent_label = g.value(subject=parent, predicate=RDFS.label)
        if parent_label:
            print(f"{node_label}, {parent_label}")
            nodes.add(node_label)
            edges.append((node_label, parent_label))
            labeled_nodes += 1
        else:
            blank_nodes += 1
    print("blank nodes %s" % blank_nodes, f"rate {blank_nodes/(blank_nodes + labeled_nodes)}")
    return edges


def get_definition_approximate_graph(g: Graph, prefix) -> dict:
    edge_list = []
    node_list = []
    for subj, pred, obj in g:
        # n = str(subj).split("/")[-1]
        node = g.value(subject=subj, predicate=RDFS.label)
        definition = g.value(subject=subj, predicate=SKOS.definition)

        if node and definition:
            node_label = f"{prefix}:{str(node)}"
            node_definition = f"{prefix}:{str(definition)}"
            if node_label is not None and node_definition is not None:
                edge_list.append((node_label, node_definition))
                node_list.extend([node_definition, node_label])
                parent = g.value(subject=subj, predicate=RDFS.subClassOf)
                if parent:
                    parent_label = f"{prefix}:{str(g.value(subject=parent, predicate=RDFS.label))}"
                    parent_definition =  f"{prefix}:{str(g.value(subject=parent, predicate=SKOS.definition))}"
                    if parent_label is not None and parent_definition is not None:
                        edge_list.extend([(parent_label, parent_definition),
                                      (node_definition, parent_definition),
                                      (node_label, parent_label)])
                        node_list.extend([parent_label, parent_definition])
    return {"nodes": node_list, "edges": edge_list}


def get_fr_subgraphs(g, prefix):
    lst = []
    temp = pd.read_csv(f"{RESOURCE_DIR}/vocabulary.csv", sep="|", names=["content", "traduction"])
    voc = dict(zip(temp["content"].tolist(),temp["traduction"].tolist()))
    print(voc)
    for subj, pred, obj in g:
        subgraph = []
        # n = str(subj).split("/")[-1]
        node = g.value(subject=subj, predicate=RDFS.label)
        definition = g.value(subject=subj, predicate=SKOS.definition)
        if node and definition:
            node_label = str(node)
            node_definition = str(definition)
            if node_label is not None and node_definition is not None:
                if node_label in voc.keys():
                    fl = voc.get(node_label)
                else:
                    fl = translate(node_label)
                    voc[node_label] = fl
                if node_definition in voc.keys():
                    fd =  voc.get(node_definition)
                else:
                    fd = translate(node_definition)
                    voc[node_definition] = fd
                subgraph.append(f"{fl if fl else node_label} -- (definition) -- {fd if fd else node_definition}")
                subgraph.append(f"{node_label} -- (definition) -- {node_definition}")
                parent = g.value(subject=subj, predicate=RDFS.subClassOf)
                if parent:
                    parent_label = str(g.value(subject=parent, predicate=RDFS.label))
                    if parent_label in voc.keys():
                        fpl = voc.get(parent_label)
                    else:
                        fpl = translate(parent_label)
                        voc[parent_label] = fpl
                    subgraph.append(f"{fl if fl else node_label} -- (subclass) -- {fpl if fpl else parent_label}")
                    subgraph.append(f"{node_label} -- (subclass) -- {parent_label}")
                    parent_definition = str(g.value(subject=parent, predicate=SKOS.definition))
                    if parent_definition in voc.keys():
                        fpd = voc.get(parent_definition)
                    else:
                        fpd = translate(parent_definition)
                        voc[parent_definition] = fpd
                    subgraph.append(
                            f"{fpl if fpl else parent_label} -- (definition) -- {fpd if fpd else parent_definition}")
                    subgraph.append(
                        f"{parent_label} -- (definition) -- {parent_definition}")

        if len(subgraph) > 0:
            for e in subgraph:
                print(e)
            print("-------------")
            lst.append(subgraph)
    with open(f"{prefix}_subgraphs.json", "w+") as f:
        lst_str = json.dumps(lst, indent=4)
        f.write(lst_str)
    f.close()


# translate into french
# connect to the vocabulary
# document -> graph, connexion to ontologies -> summaries -> vectorstore -> test


def translate(content):
    response = ollama.chat(model="llama3.2",
                           messages=[
                               {"role": "system",
                                "content": """Translate from english into french. 
                                Content is the exact provided content in english. 
                                Translation is the translation of the provided content in french. 
                                Do not provide any comment or explanation"""},
                               {"role": "user",
                                "content": content}],
                           format = ontology_schemas.SimpleTranslation.model_json_schema()
                           )
    # print(content, response['message']['content'])
    trans = ontology_schemas.SimpleTranslation.model_validate_json(response['message']['content'])
    # print(content , "---> ", trans.translation)
    return trans.translation




def propose_labels():
    print("Based on definitions propose labels")


def serialize(g: Graph, destination):
    g.serialize(destination=destination, format="json-ld")


def run_trad():
    prefix_dict = {"CarControl.rdf": "cc",
                   "MiddleOntology.rdf": "mo",
                   "TrafficEnvironment.rdf": "te",
                   "TrafficIncidents.rdf": "ti",
                   "VehicleAutomationLevels.rdf": "val",
                   "VehicleCore.rdf": "vc",
                   "VehicleParts.rdf": "vp",
                   "VehicleSignals.rdf": "vs"}
    for ontology in os.listdir(f"{ONTOLOGY_DIR}"):
        if ontology != "VehicleParts.rdf":
            print("Processing %s" % ontology)
            graph = Graph()
            g = graph.parse(source=f"{ONTOLOGY_DIR}/{ontology}")
            prefix = prefix_dict.get(ontology)
            get_fr_subgraphs(g, prefix)


def run():
    prefix_dict = {"CarControl.rdf" : "cc",
                   "MiddleOntology.rdf": "mo",
                   "TrafficEnvironment.rdf": "te",
                   "TrafficIncidents.rdf": "ti",
                   "VehicleAutomationLevels.rdf": "val",
                   "VehicleCore.rdf": "vc",
                   "VehicleParts.rdf": "vp",
                   "VehicleSignals.rdf": "vs"}
    for ontology in os.listdir(f"{ONTOLOGY_DIR}"):
        if ontology == "VehicleCore.rdf":
            f = open(f"{prefix_dict.get(ontology)}_tr_nodes.csv", "a+")
            # e = open(f"{prefix_dict.get(ontology)}_tr_edges.csv", "a+")
            print("Processing %s" % ontology)
            graph = Graph()
            g = graph.parse(source=f"{ONTOLOGY_DIR}/{ontology}")
            ontology_graph = get_definition_approximate_graph(g, prefix_dict.get(ontology))
            translation_dict = dict()
            for node in ontology_graph.get("nodes"):
                if node is not None:
                    node_str  =  node.replace(f"{prefix_dict.get(ontology)}:", "")
                    if node_str not in translation_dict.keys():
                        translation = translate(node_str)
                        translation_dict[node_str] = translation
                        f.write("%s | %s\n" % (node.replace(f"{prefix_dict.get(ontology)}:", ""), translation))

            f.flush()
            f.close()


        # G = nx.Graph()
        # G.add_nodes_from(ontology_graph["nodes"])
        # G.add_edges_from(ontology_graph["edges"])
        # plot_graph(G)

