import ollama
import pandas as pd
import seaborn as sns
from matplotlib import pyplot as plt

from resources import aco_schemas
from resources.aco_schemas import Links
from resources.aco_templates import basic_token_template


def init_with_valid_pairs_llm_1(text, valid_tokens)-> list:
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


def init_with_valid_pairs_llm_2(text, valid_tokens)->list:
    temp = []
    for i in range(len(valid_tokens)-1):
        j= i+1
        while j < len(valid_tokens):
            source = valid_tokens[i]
            cible = valid_tokens[j]
            # texte=text,
            prompt = basic_token_template.format(texte=text, source=source, cible=cible)
            response = ollama.generate(model="granite4",
                                       prompt=prompt,
                                       format=aco_schemas.Link.model_json_schema())
            link = aco_schemas.Link.model_validate_json(response.response)
            if link.node_1 == source and link.node_2 == cible:
                # print(f"{link.node_1}, {link.node_2}, {link.weight}")
                temp.append(link)
            j += 1
        i += 1
    return temp


def max_normalize_graph(links: list) -> list:
    srt = sorted([r.weight for r in links])
    max_w = srt[-1]
    updated = []
    for link in links:
        min_max_scaled_w = link.weight/max_w
        updated_link = aco_schemas.Link(node_1=link.node_1,
                                        node_2=link.node_2,
                                        weight=min_max_scaled_w)
        updated.append(updated_link)
    return updated


def plot_association_graph(links: list):
    # build a dataframe
    values = []
    for l in links:
        values.append([l.node_1, l.node_2, l.weight*100])
    df = pd.DataFrame(values, columns=["node_1", "node_2", "w"])
    print(df.info())
    pivot = df.pivot(columns="node_1", index="node_2", values="w")
    sns.heatmap(pivot, annot=True, fmt=".0f")
    # fmt=".1f"
    plt.show()


def run():
    # text = """Insert décoratif effet alu brossé sur planche de bord"""
    text = """Planificateur de voyage : le client obtient des données actualisées sur les bornes de recharge publiques"""
    # valid_toks = ["insert", "décoratif", "effet", "alu", "brossé", "planche de bord"]
    valid_toks = ["planificateur", "voyage", "client", "obtient", "données", "actualisées"," bornes de recharge", "publiques"]
    links_1 = init_with_valid_pairs_llm_1(text, valid_toks)

    # links_2 = init_with_valid_pairs_llm_2(text, valid_toks)
    # a = b = c = d = 0
    #
    # for l1 in links_1:
    #     for l2 in links_2:
    #         if l1.node_1 == l2.node_1 and l1.node_2 == l2.node_2:
    #             print(f"{l1.node_1}  {l1.node_2}  {l1.weight}  {l2.weight}")
    #             if l1.weight == l2.weight and l1.weight >= 90:
    #                 a += 1
    #             elif abs(l1.weight) - abs(l2.weight) <= 10 and l1.weight < 80:
    #                 d += 1
    #             elif abs(l1.weight) - abs(l2.weight) <= 10 and l1.weight >= 0:
    #                 a += 1
    #             elif abs(l1.weight) - abs(l2.weight) > 10 and l1.weight < 80:
    #                 b += 1
    #             elif abs(l1.weight) - abs(l2.weight) > 10 and l1.weight >= 80:
    #                 c += 1
    #             # if l1.weight == 0 and l2.weight == 0:
    #             #     d += 1
    #             # elif l1.weight == 0 and l2.weight != 0:
    #             #     b += 1
    #             # elif l1.weight != 0 and l2.weight == 0:
    #             #     c += 1
    #             # # rather yes
    #             # elif l1.weight >= 50 and l2.weight >= 50:
    #             #     if (l1.weight - l2.weight < 20) | (l2.weight - l1.weight < 20):
    #             #         a += 1
    #             #     elif l1.weight - l2.weight > 20:
    #             #         b += 1
    #             #     elif l2.weight - l1.weight > 20:
    #             #         c += 1
    #             # else:
    #             #     # rather no
    #             #     if (l1.weight - l2.weight < 50) | (l2.weight - l1.weight < 50):
    #             #         d += 1
    #             #     elif l1.weight - l2.weight < 20:
    #             #         c += 1
    #             #     elif l2.weight - l1.weight > 20:
    #             #         b += 1
    #             #
    #
    # print(a, b, c, d)
    # proportionate_agreement = ((a + d) / (a + b + c + d))
    # p_yes = ((a + b) / (a + b + c + d)) * ((a + c) / (a + b + c + d))
    # p_no = ((c + d) / (a + b + c + d)) * ((b + d) / (a + b + c + d))
    # # agreement either yes or no
    # random_agreement = p_yes + p_no
    # cappa = (proportionate_agreement - random_agreement) / (1 - random_agreement)
    # print(f"cappa {cappa}")
    normalized_1 = max_normalize_graph(links_1)
    # normalized_2 = max_normalize_graph(links_2)
    plot_association_graph(normalized_1)
    # plot_association_graph(normalized_2)


run()
