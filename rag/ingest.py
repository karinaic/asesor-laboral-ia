from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from rag.vectorstore_pinecone import añadir_documentos_pinecone as añadir_documentos
import re
import os

DOCS_PATH = "data/docs"

# ── Registro de documentos con metadatos enriquecidos ─────────────
REGISTRO_DOCUMENTOS = {
    "estatuto_trabajadores.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2015-vigente",
        "codigo_regcon": "RDL-2-2015",
        "jerarquia": 1,
        "nombre_completo": "Estatuto de los Trabajadores (RDL 2/2015)"
    },
    "ley_seguridad_social.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2015-vigente",
        "codigo_regcon": "RDL-8-2015",
        "jerarquia": 1,
        "nombre_completo": "Ley General de la Seguridad Social (RDL 8/2015)"
    },
    "ley_prevencion_riesgos.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "1995-vigente",
        "codigo_regcon": "L-31-1995",
        "jerarquia": 1,
        "nombre_completo": "Ley de Prevencion de Riesgos Laborales (L 31/1995)"
    },
    "ley_jurisdiccion_social.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2011-vigente",
        "codigo_regcon": "L-36-2011",
        "jerarquia": 1,
        "nombre_completo": "Ley Reguladora de la Jurisdiccion Social (L 36/2011)"
    },
    "rd_ertes_desempleo.pdf": {
        "tipo_norma": "real_decreto",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2020-vigente",
        "codigo_regcon": "RDL-8-2020",
        "jerarquia": 1,
        "nombre_completo": "Real Decreto-ley 8/2020 ERTEs y desempleo"
    },
    "rd_practicas_becarios.pdf": {
        "tipo_norma": "real_decreto",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2022-vigente",
        "codigo_regcon": "RD-1493-2022",
        "jerarquia": 1,
        "nombre_completo": "Real Decreto 1493/2022 practicas y becarios"
    },
    "convenio_hosteleria_estatal.pdf": {
        "tipo_norma": "convenio_colectivo",
        "sector": "hosteleria",
        "ambito_geografico": "nacional",
        "vigencia": "2022-2024",
        "codigo_regcon": "99100195012022",
        "jerarquia": 2,
        "nombre_completo": "Convenio Colectivo Estatal de Restauracion Colectiva"
    },
    "convenio_gestorias_administrativas.pdf": {
        "tipo_norma": "convenio_colectivo",
        "sector": "oficinas_despachos",
        "ambito_geografico": "nacional",
        "vigencia": "2024-2028",
        "codigo_regcon": "99002385011981",
        "jerarquia": 2,
        "nombre_completo": "IX Convenio Colectivo Estatal de Gestorias Administrativas"
    },
    "ley_trabajo_distancia.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2021-vigente",
        "codigo_regcon": "L-10-2021",
        "jerarquia": 1,
        "nombre_completo": "Ley 10/2021 de Trabajo a Distancia"
    },
    "lo_igualdad_mujeres_hombres.pdf": {
        "tipo_norma": "ley_organica",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2007-vigente",
        "codigo_regcon": "LO-3-2007",
        "jerarquia": 1,
        "nombre_completo": "Ley Organica 3/2007 para la Igualdad Efectiva de Mujeres y Hombres"
    },
    "ley_igualdad_trato_no_discriminacion.pdf": {
        "tipo_norma": "ley_estatal",
        "sector": "general",
        "ambito_geografico": "nacional",
        "vigencia": "2022-vigente",
        "codigo_regcon": "L-15-2022",
        "jerarquia": 1,
        "nombre_completo": "Ley 15/2022 Integral para la Igualdad de Trato y No Discriminacion"
    },
}


def limpiar_texto_boe(texto: str) -> str:
    """Elimina el ruido tipico de los PDFs del BOE."""
    lineas = texto.split("\n")
    lineas_limpias = []
    for linea in lineas:
        linea_strip = linea.strip()
        if not linea_strip:
            continue
        if re.match(r'^(BOLETÍN OFICIAL|BOE|Núm\.|Pág\.|Página)', linea_strip, re.IGNORECASE):
            continue
        if re.match(r'^\d+$', linea_strip):
            continue
        if re.match(r'^cve:', linea_strip, re.IGNORECASE):
            continue
        if 'www.boe.es' in linea_strip.lower():
            continue
        lineas_limpias.append(linea_strip)
    return "\n".join(lineas_limpias)


def crear_chunks(texto: str, fuente: str, meta_doc: dict) -> list:
    """
    Divide el texto en chunks con metadatos enriquecidos.
    Respeta limites de articulos y enriquece cada chunk con
    sector, ambito, vigencia, jerarquia y tipo de norma.
    """
    from langchain_core.documents import Document

    parent_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1500,
        chunk_overlap=100,
        separators=["\nArtículo", "\nArt.", "\nSección", "\nCapítulo", "\n\n", "\n", " "]
    )

    child_splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50,
        separators=["\nArtículo", "\nArt.", "\n\n", "\n", ". ", " "]
    )

    parent_chunks = parent_splitter.split_text(texto)
    parent_docs = []
    child_docs = []

    for i, parent_text in enumerate(parent_chunks):
        parent_text = parent_text.strip()
        if len(parent_text) < 50:
            continue

        num_match = re.match(r'Art[íi]culo\s+(\d+[\w.]*)', parent_text, re.IGNORECASE)
        num_articulo = f"Art. {num_match.group(1)}" if num_match else ""
        tema = inferir_tema(parent_text)
        parent_id = f"{fuente}_parent_{i}"

        metadatos_base = {
            "fuente": fuente,
            "articulo": num_articulo,
            "tema_clave": tema,
            "tipo": "parent",
            "parent_id": parent_id,
            # Metadatos enriquecidos
            "tipo_norma": meta_doc.get("tipo_norma", "desconocido"),
            "sector": meta_doc.get("sector", "general"),
            "ambito_geografico": meta_doc.get("ambito_geografico", "nacional"),
            "vigencia": meta_doc.get("vigencia", ""),
            "codigo_regcon": meta_doc.get("codigo_regcon", ""),
            "jerarquia": meta_doc.get("jerarquia", 1),
            "nombre_completo": meta_doc.get("nombre_completo", fuente),
        }

        parent_docs.append(Document(
            page_content=parent_text,
            metadata=metadatos_base
        ))

        child_chunks = child_splitter.split_text(parent_text)
        for j, child_text in enumerate(child_chunks):
            child_text = child_text.strip()
            if len(child_text) < 30:
                continue
            meta_child = {**metadatos_base, "tipo": "child"}
            child_docs.append(Document(
                page_content=child_text,
                metadata=meta_child
            ))

    return parent_docs, child_docs


def procesar_documentos(ruta_docs: str = DOCS_PATH):
    """Carga, limpia, divide e indexa todos los documentos."""
    import json

    todos_child_docs = []
    todos_parent_docs = []

    for archivo in os.listdir(ruta_docs):
        ruta = os.path.join(ruta_docs, archivo)
        if not (archivo.endswith(".pdf") or archivo.endswith(".txt")):
            continue

        print(f"📄 Procesando: {archivo}")

        meta_doc = REGISTRO_DOCUMENTOS.get(archivo, {
            "tipo_norma": "desconocido",
            "sector": "general",
            "ambito_geografico": "nacional",
            "vigencia": "",
            "codigo_regcon": "",
            "jerarquia": 3,
            "nombre_completo": archivo
        })

        if meta_doc["tipo_norma"] == "desconocido":
            print(f"   ⚠️  Documento no registrado en REGISTRO_DOCUMENTOS: {archivo}")

        try:
            if archivo.endswith(".pdf"):
                loader = PyPDFLoader(ruta)
            else:
                loader = TextLoader(ruta, encoding="utf-8")

            paginas = loader.load()
            texto_completo = "\n".join([p.page_content for p in paginas])
            texto_limpio = limpiar_texto_boe(texto_completo)

            parent_docs, child_docs = crear_chunks(texto_limpio, archivo, meta_doc)
            todos_parent_docs.extend(parent_docs)
            todos_child_docs.extend(child_docs)

            print(f"   → {len(parent_docs)} parents, {len(child_docs)} child chunks")
            print(f"   → Sector: {meta_doc['sector']} | Jerarquia: {meta_doc['jerarquia']} | Vigencia: {meta_doc['vigencia']}")

        except Exception as e:
            print(f"   ⚠️  Error procesando {archivo}: {e}")

    # Guarda parents en disco
    os.makedirs("data", exist_ok=True)
    with open("data/parent_docs.json", "w", encoding="utf-8") as f:
        json.dump([{
            "content": d.page_content,
            "metadata": d.metadata
        } for d in todos_parent_docs], f, ensure_ascii=False, indent=2)
    print(f"\n💾 {len(todos_parent_docs)} parent docs guardados.")

    if todos_child_docs:
        añadir_documentos(todos_child_docs)
        print(f"✅ Total: {len(todos_child_docs)} child chunks indexados en Pinecone.")
    else:
        print("⚠️  No se encontraron documentos.")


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
    if any(p in texto for p in ["salario", "sueldo", "retribución", "nómina", "tabla salarial"]):
        return "salario"
    if any(p in texto for p in ["contrato", "jornada", "horario"]):
        return "contrato"
    if any(p in texto for p in ["excedencia", "suspensión"]):
        return "excedencia"
    if any(p in texto for p in ["nocturnidad", "plus", "complemento"]):
        return "salario"
    if any(p in texto for p in ["subrogacion", "sucesion", "empresa"]):
        return "subrogacion"
    return "general"


if __name__ == "__main__":
    procesar_documentos()