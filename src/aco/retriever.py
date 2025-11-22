import numpy as np
from langchain_classic.chains.retrieval_qa.base import RetrievalQA
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaLLM, OllamaEmbeddings

from definitions import RESOURCE_DIR


def cosine_sim_score(v1, v2):
    return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))

def retrieve(text):
    completion_model = OllamaLLM(model="llama3.2")
    embed_model = OllamaEmbeddings(model="mxbai-embed-large")
    persisted_vectorstore = FAISS.load_local(f"{RESOURCE_DIR}/vectors", embed_model,
                                                  allow_dangerous_deserialization=True)
    qa = RetrievalQA.from_chain_type(llm=completion_model, chain_type="stuff",
                                          retriever=persisted_vectorstore.as_retriever())


    result = qa.invoke(text)
    v1 = embed_model.embed_query(result["query"])
    v2 = embed_model.embed_documents(result["result"])[0]

    score = cosine_sim_score(v1, v2)
    print(result)
    print(score)
    return result.get("result"), score

retrieve("""Quels équipements et matérieux sont liés aux roues? """)
# Les jantes de véhicules peuvent être fabriquées à partir de divers matériaux, tels que le métal (par exemple, l'aluminium ou le fer) ou les polymères