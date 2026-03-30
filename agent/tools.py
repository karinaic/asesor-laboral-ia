from langchain.tools import tool
from anthropic import Anthropic
from dotenv import load_dotenv
from agent.prompts import CLASIFICACION_PROMPT
import os

load_dotenv()
client = Anthropic()


@tool
def clasificar_pregunta(consulta: str) -> str:
    """
    Clasifica la consulta laboral en una categoría temática.
    Úsala siempre como primer paso antes de buscar normativa.
    """
    prompt = CLASIFICACION_PROMPT.format(consulta=consulta)
    response = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=50,
        messages=[{"role": "user", "content": prompt}]
    )
    categoria = response.content[0].text.strip().lower()
    categorias_validas = [
        "permiso", "vacaciones", "despido", "baja",
        "desempleo", "contrato", "salario", "excedencia",
        "prevencion", "fuera_ambito"
    ]
    return categoria if categoria in categorias_validas else "fuera_ambito"


@tool
def buscar_normativa(consulta: str, categoria: str) -> str:
    """
    Busca artículos legales relevantes en la base de conocimiento.
    Úsala después de clasificar la pregunta.
    """
    from rag.vectorstore_pinecone import buscar_fragmentos_pinecone
    resultados = buscar_fragmentos_pinecone(consulta, categoria, k=6)
    if not resultados:
        return "No se encontraron artículos relevantes en la base de conocimiento."
    contexto = ""
    for i, r in enumerate(resultados, 1):
        fuente = r.metadata.get("fuente", "Fuente desconocida")
        articulo = r.metadata.get("articulo", "")
        contexto += f"\n[{i}] {fuente} {articulo}\n{r.page_content}\n"
    return contexto


@tool
def verificar_ambito(consulta: str) -> str:
    """
    Verifica si la consulta está dentro del ámbito laboral.
    Úsala cuando no estés seguro de si debes responder.
    """
    palabras_clave_laborales = [
        "trabajo", "empresa", "jornada", "salario", "sueldo",
        "vacaciones", "permiso", "baja", "despido", "contrato",
        "nómina", "convenio", "empleado", "trabajador", "erte",
        "paro", "desempleo", "excedencia", "accidente laboral"
    ]
    consulta_lower = consulta.lower()
    coincidencias = [p for p in palabras_clave_laborales if p in consulta_lower]
    if coincidencias:
        return f"DENTRO_AMBITO: palabras clave detectadas: {', '.join(coincidencias)}"
    return "FUERA_AMBITO: la consulta no parece relacionada con derecho laboral"