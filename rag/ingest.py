from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from rag.vectorstore_pinecone import añadir_documentos_pinecone as añadir_documentos
import re
import os

DOCS_PATH = "data/docs"


def limpiar_texto_boe(texto: str) -> str:
    """
    Elimina el ruido típico de los PDFs del BOE:
    cabeceras, pies de página, números de página, etc.
    """
    lineas = texto.split("\n")
    lineas_limpias = []

    for linea in lineas:
        linea_strip = linea.strip()

        # Elimina líneas vacías múltiples
        if not linea_strip:
            continue

        # Elimina cabeceras del BOE
        if re.match(r'^(BOLETÍN OFICIAL|BOE|Núm\.|Pág\.|Página)', linea_strip, re.IGNORECASE):
            continue

        # Elimina números de página solos
        if re.match(r'^\d+$', linea_strip):
            continue

        # Elimina líneas tipo "cve: BOE-A-2015..."
        if re.match(r'^cve:', linea_strip, re.IGNORECASE):
            continue

        # Elimina URLs del BOE
        if 'www.boe.es' in linea_strip.lower():
            continue

        lineas_limpias.append(linea_strip)

    return "\n".join(lineas_limpias)


def crear_parent_child_chunks(texto: str, fuente: str) -> tuple:
    """
    Crea dos niveles de chunks:
    - Parent: artículos completos (~1500 tokens) — para contexto al LLM
    - Child: fragmentos pequeños (~300 tokens) — para búsqueda precisa
    Retorna (parent_docs, child_docs)
    """
    from langchain_core.documents import Document

    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=100,
        separators=["\nArtículo", "\nSección", "\nCapítulo", "\n\n", "\n", " "]
    )

    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50,
        separators=["\nArtículo", "\n\n", "\n", ". ", " "]
    )

    parent_chunks = parent_splitter.split_text(texto)
    parent_docs = []
    child_docs = []

    for i, parent_text in enumerate(parent_chunks):
        parent_text = parent_text.strip()
        if len(parent_text) < 50:
            continue

        num_match = re.match(r'Artículo\s+(\d+[\w]*)', parent_text, re.IGNORECASE)
        num_articulo = f"Art. {num_match.group(1)}" if num_match else ""
        tema = inferir_tema(parent_text)
        parent_id = f"{fuente}_parent_{i}"

        parent_doc = Document(
            page_content=parent_text,
            metadata={
                "fuente": fuente,
                "articulo": num_articulo,
                "tema": tema,
                "tipo": "parent",
                "parent_id": parent_id
            }
        )
        parent_docs.append(parent_doc)

        # Crea child chunks del parent
        child_chunks = child_splitter.split_text(parent_text)
        for j, child_text in enumerate(child_chunks):
            child_text = child_text.strip()
            if len(child_text) < 30:
                continue
            child_docs.append(Document(
                page_content=child_text,
                metadata={
                    "fuente": fuente,
                    "articulo": num_articulo,
                    "tema": tema,
                    "tipo": "child",
                    "parent_id": parent_id
                }
            ))

    return parent_docs, child_docs


def procesar_documentos(ruta_docs: str = DOCS_PATH):
    """
    Carga, limpia, divide e indexa todos los documentos.
    Indexa child chunks en Pinecone, guarda parents en disco.
    """
    import json

    todos_child_docs = []
    todos_parent_docs = []

    for archivo in os.listdir(ruta_docs):
        ruta = os.path.join(ruta_docs, archivo)
        if not (archivo.endswith(".pdf") or archivo.endswith(".txt")):
            continue

        print(f"📄 Procesando: {archivo}")
        try:
            if archivo.endswith(".pdf"):
                loader = PyPDFLoader(ruta)
            else:
                loader = TextLoader(ruta, encoding="utf-8")

            paginas = loader.load()
            texto_completo = "\n".join([p.page_content for p in paginas])

            # Limpieza de ruido BOE
            texto_limpio = limpiar_texto_boe(texto_completo)

            # Parent-Child chunking
            parent_docs, child_docs = crear_parent_child_chunks(texto_limpio, archivo)

            todos_parent_docs.extend(parent_docs)
            todos_child_docs.extend(child_docs)

            print(f"   → {len(parent_docs)} parents, {len(child_docs)} child chunks")

        except Exception as e:
            print(f"   ⚠️  Error procesando {archivo}: {e}")

    # Guarda parents en disco para recuperación posterior
    parents_path = "data/parent_docs.json"
    os.makedirs("data", exist_ok=True)
    with open(parents_path, "w", encoding="utf-8") as f:
        json.dump([{
            "content": d.page_content,
            "metadata": d.metadata
        } for d in todos_parent_docs], f, ensure_ascii=False, indent=2)
    print(f"\n💾 {len(todos_parent_docs)} parent docs guardados en {parents_path}")

    # Indexa child chunks en Pinecone
    if todos_child_docs:
        añadir_documentos(todos_child_docs)
        print(f"✅ Total: {len(todos_child_docs)} child chunks indexados en Pinecone.")
    else:
        print("⚠️  No se encontraron documentos para procesar.")


def inferir_tema(texto: str) -> str:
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