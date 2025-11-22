import json
import os
from typing import List
from uuid import uuid4

import ollama
import pydantic_core
from langchain_community.docstore import InMemoryDocstore

from definitions import RESOURCE_DIR
from resources import ontology_schemas
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import FAISS
import faiss


def sumup(onto_rels: str):
    response = ollama.chat(model="llama3.2",
                           messages=[
                               {"role": "system",
                                "content": """Provide a well written short summary in french based on the list of ontology relations.
                                Reproducing ontology definitions or labels is allowed.
                                Do not give any comment or explanation or additional information."""},
                               {"role": "user",
                                "content": onto_rels}],
                           format = ontology_schemas.SimpleSumup.model_json_schema()
                           )
    # print(content, response['message']['content'])
    try:
        s = ontology_schemas.SimpleSumup.model_validate_json(response['message']['content'])
        print(s)
    except pydantic_core._pydantic_core.ValidationError:
        return onto_rels.replace("\n", " ").strip()
    return s.sumup


def run_sumup():
    prefix_list = ["cc", "mo","te", "ti", "val", "vc", "vp", "vs"]
    vals = []
    for subgraphs in os.listdir(f"{RESOURCE_DIR}/subgraphs"):
        subgraph_list = json.load(open(f"{RESOURCE_DIR}/subgraphs/{subgraphs}", "r"))
        for subgraph in subgraph_list:
            clean_rels = [r for r in subgraph if "None" not in r and "texte n'a été fourni." not in r]
            llm_input = "\n".join(clean_rels)
            s = sumup(llm_input)
            vals.append({"ontology_relations": clean_rels, "summary": s})
    with open(f"{RESOURCE_DIR}/summaries_2.json", "w+") as f:
        lst_str = json.dumps(vals, indent=4)
        f.write(lst_str)
    f.close()



def create_langchain_documents():
    records = json.load(open(f"{RESOURCE_DIR}/summaries_2.json", "r"))
    docs: List[Document] = []
    for record in records:
        text = f"""{record.get("summary")}"""
        doc = Document(page_content=text, metadata=record)
        docs.append(doc)
    return docs


def store(documents: list):
    embeddings = OllamaEmbeddings(model="mxbai-embed-large")
    vectorstore = FAISS.from_documents(documents, embeddings)
    vectorstore.save_local(f"{RESOURCE_DIR}/vectors")


run_sumup()
docs = create_langchain_documents()
print("docs", len(docs))
store(docs)