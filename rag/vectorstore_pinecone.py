from pinecone import Pinecone, ServerlessSpec
from langchain_pinecone import PineconeVectorStore
from langchain_huggingface import HuggingFaceEmbeddings
from dotenv import load_dotenv
import os

load_dotenv()

INDEX_NAME = "asesor-laboral"

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

def get_pinecone_client():
    return Pinecone(api_key=os.getenv("PINECONE_API_KEY"))

def get_vectorstore():
    return PineconeVectorStore(
        index_name=INDEX_NAME,
        embedding=embeddings
    )

def buscar_fragmentos_pinecone(consulta: str, categoria: str = None, k: int = 6):
    vectorstore = get_vectorstore()
    resultados = vectorstore.similarity_search(consulta, k=k)
    return resultados

def añadir_documentos_pinecone(documentos):
    pc = get_pinecone_client()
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