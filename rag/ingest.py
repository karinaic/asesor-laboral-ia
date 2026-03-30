from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from rag.vectorstore_pinecone import añadir_documentos_pinecone as añadir_documentos
import os

DOCS_PATH = "data/docs"

def cargar_documento(ruta: str):
    """Carga un documento PDF o TXT."""
    if ruta.endswith(".pdf"):
        loader = PyPDFLoader(ruta)
    elif ruta.endswith(".txt"):
        loader = TextLoader(ruta, encoding="utf-8")
    else:
        raise ValueError(f"Formato no soportado: {ruta}")
    return loader.load()


def procesar_documentos(ruta_docs: str = DOCS_PATH):
    """
    Carga, divide e indexa todos los documentos de la carpeta data/docs.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,
        chunk_overlap=100,
        separators=["\nArtículo", "\nCAPÍTULO", "\nCapítulo", "\n\n", "\n", " "]
    )

    todos_los_docs = []

    for archivo in os.listdir(ruta_docs):
        ruta = os.path.join(ruta_docs, archivo)
        if not (archivo.endswith(".pdf") or archivo.endswith(".txt")):
            continue

        print(f"📄 Procesando: {archivo}")
        try:
            documentos = cargar_documento(ruta)
            fragmentos = splitter.split_documents(documentos)

            for frag in fragmentos:
                frag.metadata["fuente"] = archivo
                frag.metadata["tema"] = inferir_tema(frag.page_content)

            todos_los_docs.extend(fragmentos)
            print(f"   → {len(fragmentos)} fragmentos generados")

        except Exception as e:
            print(f"   ⚠️  Error procesando {archivo}: {e}")

    if todos_los_docs:
        añadir_documentos(todos_los_docs)
        print(f"\n✅ Total: {len(todos_los_docs)} fragmentos indexados.")
    else:
        print("⚠️  No se encontraron documentos para procesar.")


def inferir_tema(texto: str) -> str:
    """Infiere el tema de un fragmento por palabras clave."""
    texto = texto.lower()
    if any(p in texto for p in ["permiso", "licencia", "días libres"]):
        return "permiso"
    if any(p in texto for p in ["vacacion", "descanso anual"]):
        return "vacaciones"
    if any(p in texto for p in ["despido", "extinción", "indemnización"]):
        return "despido"
    if any(p in texto for p in ["incapacidad", "baja médica", "enfermedad"]):
        return "baja"
    if any(p in texto for p in ["desempleo", "prestación", "erte", "sepe"]):
        return "desempleo"
    if any(p in texto for p in ["salario", "sueldo", "retribución", "nómina"]):
        return "salario"
    if any(p in texto for p in ["contrato", "jornada", "horario"]):
        return "contrato"
    if any(p in texto for p in ["excedencia", "suspensión"]):
        return "excedencia"
    return "general"


if __name__ == "__main__":
    procesar_documentos()