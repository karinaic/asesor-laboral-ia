from pinecone import Pinecone, ServerlessSpec
from langchain_pinecone import PineconeVectorStore
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from dotenv import load_dotenv
import os
import json

load_dotenv()

INDEX_NAME = "asesor-laboral"
PARENTS_PATH = "data/parent_docs.json"

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    encode_kwargs={"normalize_embeddings": True}
)


def get_vectorstore():
    return PineconeVectorStore(
        index_name=INDEX_NAME,
        embedding=embeddings
    )


def cargar_parent_docs() -> list:
    if not os.path.exists(PARENTS_PATH):
        return []
    with open(PARENTS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [Document(page_content=d["content"], metadata=d["metadata"]) for d in data]


def ensemble_manual(consulta: str, semantico_docs: list, bm25_docs: list, k: int = 6) -> list:
    """
    Combina resultados semánticos y BM25 manualmente.
    40% peso BM25, 60% peso semántico.
    """
    scores = {}

    for i, doc in enumerate(semantico_docs):
        key = doc.page_content[:100]
        scores[key] = {"doc": doc, "score": (len(semantico_docs) - i) * 0.6}

    for i, doc in enumerate(bm25_docs):
        key = doc.page_content[:100]
        if key in scores:
            scores[key]["score"] += (len(bm25_docs) - i) * 0.4
        else:
            scores[key] = {"doc": doc, "score": (len(bm25_docs) - i) * 0.4}

    ordenados = sorted(scores.values(), key=lambda x: x["score"], reverse=True)
    return [item["doc"] for item in ordenados[:k]]


def buscar_fragmentos_pinecone(consulta: str, categoria: str = None, k: int = 10) -> list:
    """
    Búsqueda híbrida: semántica (Pinecone) + exacta (BM25).
    Recupera child chunks y devuelve sus parent docs completos.
    """
    vectorstore = get_vectorstore()

    # Búsqueda semántica
    semantico_docs = vectorstore.similarity_search(consulta, k=k)

    # Búsqueda BM25
    parent_docs = cargar_parent_docs()
    if parent_docs:
        bm25_retriever = BM25Retriever.from_documents(parent_docs)
        bm25_retriever.k = k
        bm25_docs = bm25_retriever.invoke(consulta)
    else:
        bm25_docs = []

    # Combina resultados
    if bm25_docs:
        child_results = ensemble_manual(consulta, semantico_docs, bm25_docs, k=k)
    else:
        child_results = semantico_docs

    # Devuelve parents completos
    if not parent_docs:
        return child_results[:k]

    parent_map = {d.metadata.get("parent_id"): d for d in parent_docs}
    vistos = set()
    resultados_finales = []

    for child in child_results:
        parent_id = child.metadata.get("parent_id")
        if parent_id and parent_id not in vistos and parent_id in parent_map:
            resultados_finales.append(parent_map[parent_id])
            vistos.add(parent_id)
        elif not parent_id and id(child) not in vistos:
            resultados_finales.append(child)
            vistos.add(id(child))

    return resultados_finales[:k]


def añadir_documentos_pinecone(documentos: list):
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

    if INDEX_NAME not in [i.name for i in pc.list_indexes()]:
        pc.create_index(
            name=INDEX_NAME,
            dimension=384,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1")
        )

    vectorstore = PineconeVectorStore.from_documents(
        documents=documentos,
        embedding=embeddings,
        index_name=INDEX_NAME
    )
    print(f"✅ {len(documentos)} fragmentos añadidos a Pinecone.")
    return vectorstore