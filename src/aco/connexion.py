from ast import literal_eval
from typing import List

import networkx as nx
import ollama
import pandas as pd
import pydantic_core
from matplotlib import pyplot as plt

from definitions import OUTPUT_DIR
from resources.aco_schemas import Relations, Relation, Targets
from resources.aco_templates import rels_selection_template, basic_template, basic_token_template, \
    isa_augmentation_template, carac_augmentation_template, has_part_augmentation_template, \
    object_mater_augmentation_template, color_augmentation_template, lieu_augmentation_template
from src import relation_extraction
from resources import aco_schemas, ontology_schemas


def init_with_valid_pairs(text, valid_tokens):
    temp = []
    for i in range(len(valid_tokens)-1):
        j= i+1
        while j < len(valid_tokens):
            source = valid_tokens[i]
            cible = valid_tokens[j]
            # texte=text,
            prompt = basic_token_template.format(texte=text, source=source, cible=cible)
            response = ollama.generate(model="llama3.2",
                                       prompt=prompt,
                                       format=aco_schemas.Link.model_json_schema())
            link = aco_schemas.Link.model_validate_json(response.response)
            if link.node_1 == source and link.node_2 == cible:
                print(f"{link.node_1}, {link.node_2}, {link.weight}")
                temp.append(link)
            j += 1
        i += 1
    return temp


def init_aco_graph(texte):
    prompt = basic_template.format(texte=texte)
    response = ollama.generate(model="llama3.2",
                               prompt=prompt,
                               format=aco_schemas.Links.model_json_schema())
    links = aco_schemas.Links.model_validate_json(response.response)
    return links


# def check_relation():
#
#

def qualify_associations(links, text, thres=50) -> list:
    rels = []
    print(len(links))
    for link in links:
        if link.weight > thres:
            associated = Relation(source=link.node_1, relation_type="r_associated", target=link.node_2, poids=link.weight)
            prompt = rels_selection_template.format(source=link.node_1, cible=link.node_2, text=text)
            response = ollama.generate(model="llama3.2",
                                       prompt=prompt,
                                       format=aco_schemas.Relations.model_json_schema())
            resp = aco_schemas.Relations.model_validate_json(response.response)
            rels_out = [r for r in resp.relations if r.source == link.node_1 and r.target == link.node_2]
            for rel_out in rels_out:
                if rel_out.poids > thres:
                    rels.append(rel_out)
                    # rels.append(f"{rel_out.source}, {rel_out.target}, {rel_out.relation_type}, {rel_out.poids}")
                else:
                    rels.append(associated)
                    # rels.append(f"{link.node_1}, r_associated, {link.node_2}, {link.weight}")
            prompt = rels_selection_template.format(source=link.node_2, cible=link.node_1, text=text)
            response = ollama.generate(model="llama3.2",
                                       prompt=prompt,
                                       format=aco_schemas.Relations.model_json_schema())
            resp = aco_schemas.Relations.model_validate_json(response.response)

            rels_in = [r for r in resp.relations if r.source == link.node_2 and r.target == link.node_1]
            for rel_in in rels_in:
                if rel_in.poids > thres:
                    rels.append(rel_in)
                    # rels.append(f"{rel_in.source}, {rel_in.target}, {rel_in.relation_type}, {rel_in.poids}")
                else:
                    rels.append(associated)
                    # rels.append(f"{link.node_2}, r_associated, {link.node_1}, {link.weight}")
            # rels.extend(rels_in)
    return rels


def normalize_graph(relations: list) -> list:
    srt = sorted([r.poids for r in relations])
    max_w = srt[-1]
    min_w = srt[0]
    updated = []

    for relation in relations:
        # min_max_scaled_w = (relation.poids-min_w)/(max_w - min_w)
        min_max_scaled_w = relation.poids/max_w
        updated_relation = aco_schemas.Relation(source=relation.source,
                                                target=relation.target,
                                                poids=min_max_scaled_w,
                                                relation_type=relation.relation_type)
        print(relation.poids, ">>", updated_relation.poids)
        updated.append(updated_relation)
    # res = Relations(updated)
    # res.__set_relation_list__(updated)
    return updated


def run_relations(source, cible, text):
    prompt = rels_selection_template.format(source=source, cible=cible, text=text)
    response = ollama.generate(model="llama3.2",
                               prompt=prompt,
                               format=aco_schemas.Relations.model_json_schema())
    rel = aco_schemas.Relations.model_validate_json(response.response)
    return rel


def test(texte):
    links = init_aco_graph(texte)
    rels = []
    for link in links.links:
        rels.extend(run_relations(link.node_1, link.node_2, texte).relations)
        rels.extend(run_relations(link.node_2, link.node_1, texte).relations)
    # rels.extend(links.links)
    print(rels)
    for r in rels:
        if type(r) == Relation:
            print(r.source, r.relation_type, r.target, r.poids)
    updated = normalize_graph(rels)
    return rels


def augment_relations(relations:list, thres: int=50)-> list[Relation]:
    result = []
    overall = 0
    templates = {
        "r_carac": carac_augmentation_template,
        "r_isa": isa_augmentation_template,
        "r_has_part": has_part_augmentation_template,
        "r_object_mater": object_mater_augmentation_template,
        "r_color": color_augmentation_template,
        "r_lieu": lieu_augmentation_template
    }
    sources = set(r.source for r in relations if r.poids > 0)
    for term in sources:
        for r, t in templates.items():
            content = t.format(term=term)
            response = ollama.chat(model="llama3.2",
                                   messages=[
                                           {"role": "user",
                                            "content": content}],
                                   format=Targets.model_json_schema()
                                   )
            rels = Targets.model_validate_json(response['message']['content'])
            for rel in rels.targets:
                if rel.poids > thres:
                    res = Relation(source=term, relation_type=r, target=rel.target, poids=rel.poids)
                    result.append(res)
                    overall += 1
                else:
                    overall += 1
    print("overal relations", overall, "accepted relations", len(result))
    return result


def document_summary(rels, text):
    response = ollama.chat(model="llama3.2",
                           messages=[
                               {"role": "system",
                                "content": """Provide very short summary in french based on the semantic relations.
                                Do not provide any comment, do not add any additional information.
                                Do not repeat the relation types.
                                Use the corresponding textual equivalent.
                                Do not repeat yourself. 
                                Use only the relations that are relevant to speak about %s 
                                The output must be the text not a list of relations.
                                """ % text},
                               {"role": "user",
                                "content": rels}],
                           format=ontology_schemas.SimpleSumup.model_json_schema()
                           )
    # print(content, response['message']['content'])
    try:
        s = ontology_schemas.SimpleSumup.model_validate_json(response['message']['content'])
        print(text)
        print(rels)
        print(s)
        print("---------------------")

    except pydantic_core._pydantic_core.ValidationError:
        return "!!"
    return s.sumup





def append_model(valid_tokens, model):
    if type(valid_tokens) == set:
        vt = list(valid_tokens)
        vt.append(model)
        return vt
    else:
        valid_tokens.append(model)
        return valid_tokens


def prepend_model(text, model):
    return "Pour %s, %s" % (model, text)


def get_rel_set(rels: List[Relation]):
    rel_set = set()
    nodes = set()

    edges = []
    for rel in rels:
        nodes.add(rel.source)
        nodes.add(rel.target)
        if rel.source != rel.target:
            edges.append((rel.source, rel.target, rel.poids))
            # , {rel.poids}
            rel_set.add(f"{rel.source} -- ({rel.relation_type.replace("r_", "")}) -- {rel.target}")
    # we = [('Skoda Enyaq', 'gris', 100.0), ('Skoda Enyaq', 'jante', 80.0),
    #  ('tissu', 'planche de bord', 80.0), ('gris', 'alliage', 100.0),
    #  ('habillage', 'jante', 80.0), ('habillage', 'planche de bord', 100.0),
    #  ('planche de bord', 'noir', 80.0),('planche de bord', 'gris', 80.0),
    #  ('Skoda Enyaq', "autonomie", 80.0),
    #  ('Skoda Enyaq', "design", 70.0), ("alliage", "résistance aux chocs", 80.0),
    #  ('Skoda Enyaq', 'coupé électrique', 80.0), ('Skoda Enyaq', 'SUV électrique', 80.0), ('Skoda Enyaq', 'ville', 75.0),
    #  ('alliage', "resistances à l'amalgame", 80.0), ('alliage', 'conductivité thermique', 70.0),
    #  ('alliage', 'resistances électriques', 90.0), ('alliage', 'durabilité', 85.0)]
    #
    #
    # nds = ['design', 'noir', 'alliage', 'resistances électriques',
    #        "resistances à l'amalgame", 'résistance aux chocs', 'planche de bord', 'coupé électrique',
    #        'Skoda Enyaq', 'conductivité thermique', 'ville', 'habillage', 'durabilité',
    #        'SUV électrique', 'gris', 'tissu', 'jante']
    #
    G = nx.DiGraph()
    G.add_nodes_from(nodes)
    # print(edges)
    G.add_weighted_edges_from(edges)
    # print(G.edges)
    # print(G.nodes)
    # # for edge in eds:
    # #     G.add_edge(edge[0], edge[1])
    # G.add_edges_from(edges)
    # pos = nx.spring_layout(G)
    print(G.degree, G.number_of_edges(), G.number_of_nodes())
    nx.draw(G, with_labels=True)
    plt.show()

    return rel_set

# get_rel_set([])



def test_whole_process():
    # text = """
    #         Pour Skoda Enyaq, Habillage tissu gris  sur planche de bord. Jantes en alliage 19”."""
    # valid_toks = ['tissu', 'gris', 'habillage', 'jante', 'alliage', 'planche de bord']

    text = """Planificateur de voyage : le client obtient des données actualisées sur les bornes de recharge publiques"""
    # valid_toks = ["insert", "décoratif", "effet", "alu", "brossé", "planche de bord"]
    valid_toks = ["planificateur", "voyage", "client", "obtient", "données", "actualisées", "bornes de recharge"]

    links = init_with_valid_pairs(text, valid_toks)
    # 'Skoda Enyaq',
    print("accepted links", len(links))
    rels = qualify_associations(links, text, 50)
    print("relations :", len(rels))
    augmented = augment_relations(rels, 50)
    print("augmented relations :", len(augmented))
    rels.extend(augmented)
    rel_set = get_rel_set(rels)
    for rel in rels:
        rel_set.add(f"{rel.source} -- ({rel.relation_type.replace("r_", "")}) -- {rel.target}, ")
    rs = "\n".join(list(rel_set))
    summary = document_summary(rs, valid_toks)
    print(summary)



def run_on_sample():
    df = pd.read_csv(f"{OUTPUT_DIR}/data_mwt_loc_nodes.csv", sep=";")
    print(df.info())
#     sample = df.sample(10)
#     sub = sample[["model", "updated_text", "considered_tokens"]]
#     sub["links"] = sub.apply(lambda x: init_with_valid_pairs(prepend_model(x["updated_text"], x["model"]), append_model(literal_eval(x["considered_tokens"]), x["model"])), axis=1)
#     sub.to_csv("temp1.csv", sep=";", index=False)
#     sub["relations"] = sub["links"].apply(qualify_associations)
#     sub.to_csv("temp1.csv", sep=";", index=False)
#     sub["augmented_relations"] = sub.apply(lambda x: augment_relations(x["relations"], 50), axis=1)
#     sub["relation_set"] = sub["augmented_relations"].apply(get_rel_set)
#     sub["summary"] = sub.apply(lambda x: document_summary(x["relation_set"], x["updated_text"]))
#     sub.to_json("sample.json", orient="records")
#
#
# test_whole_process()
run_on_sample()