import chromadb
from chromadb.utils import embedding_functions
from dotenv import load_dotenv
import os

load_dotenv()

CHROMA_PATH = "data/chroma_db"
COLLECTION_NAME = "normativa_laboral"

embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="paraphrase-multilingual-mpnet-base-v2"
)

def get_collection():
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn
    )
    return collection


def buscar_fragmentos(consulta: str, categoria: str = None, k: int = 4):
    """
    Busca los fragmentos más relevantes para una consulta.
    Devuelve una lista de documentos con metadata.
    """
    from langchain_community.vectorstores import Chroma
    from langchain_community.embeddings import HuggingFaceEmbeddings

    embeddings = HuggingFaceEmbeddings(
        model_name="paraphrase-multilingual-mpnet-base-v2"
    )

    vectorstore = Chroma(
        persist_directory=CHROMA_PATH,
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME
    )

    filtro = {"tema": categoria} if categoria and categoria != "fuera_ambito" else None

    try:
        if filtro:
            resultados = vectorstore.similarity_search(consulta, k=k, filter=filtro)
        else:
            resultados = vectorstore.similarity_search(consulta, k=k)
    except Exception:
        resultados = vectorstore.similarity_search(consulta, k=k)

    return resultados


def añadir_documentos(documentos):
    """
    Añade documentos a la base de datos vectorial.
    """
    from langchain_community.vectorstores import Chroma
    from langchain_community.embeddings import HuggingFaceEmbeddings

    embeddings = HuggingFaceEmbeddings(
        model_name="paraphrase-multilingual-mpnet-base-v2"
    )

    vectorstore = Chroma.from_documents(
        documents=documentos,
        embedding=embeddings,
        persist_directory=CHROMA_PATH,
        collection_name=COLLECTION_NAME
    )

    print(f"✅ {len(documentos)} fragmentos añadidos a la base de datos.")
    return vectorstore