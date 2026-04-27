from ethics.audit_log import anonimizar_pii
from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from agent.tools import clasificar_pregunta, buscar_normativa, verificar_ambito
from agent.prompts import SYSTEM_PROMPT
from dotenv import load_dotenv
import operator

load_dotenv()

# ── Estado del agente ──────────────────────────────────────────────
class EstadoAgente(TypedDict):
    messages: Annotated[list, operator.add]
    categoria: str
    contexto_legal: str
    dentro_ambito: bool
    chunk_ids: list  # nuevo


# ── Modelo LLM ────────────────────────────────────────────────────
llm = ChatAnthropic(
    model="claude-sonnet-4-5",
    max_tokens=1500
)

tools = [clasificar_pregunta, buscar_normativa, verificar_ambito]
llm_con_tools = llm.bind_tools(tools)


# ── Nodos del grafo ───────────────────────────────────────────────
def nodo_verificar(estado: EstadoAgente) -> dict:
    """Verifica si la consulta está dentro del ámbito laboral."""
    consulta = estado["messages"][-1].content
    resultado = verificar_ambito.invoke({"consulta": consulta})
    dentro = resultado.startswith("DENTRO_AMBITO")
    return {"dentro_ambito": dentro}


def nodo_clasificar(estado: EstadoAgente) -> dict:
    """Clasifica la consulta en una categoría temática."""
    consulta = estado["messages"][-1].content
    categoria = clasificar_pregunta.invoke({"consulta": consulta})
    return {"categoria": categoria}


def nodo_buscar(estado: EstadoAgente) -> dict:
    """Busca normativa relevante en la base de datos vectorial."""
    consulta = estado["messages"][-1].content
    categoria = estado.get("categoria", "general")
    contexto = buscar_normativa.invoke({
        "consulta": consulta,
        "categoria": categoria
    })
    
    # Extrae chunk_ids para trazabilidad en auditoria
    from rag.vectorstore_pinecone import buscar_fragmentos_pinecone
    fragmentos = buscar_fragmentos_pinecone(consulta, k=6)
    chunk_ids = [
        f"{f.metadata.get('fuente','')}-{f.metadata.get('articulo','')}-{i}"
        for i, f in enumerate(fragmentos)
    ]
    
    return {"contexto_legal": contexto, "chunk_ids": chunk_ids}


def nodo_generar(estado: EstadoAgente) -> dict:
    """Genera la respuesta final con el LLM usando Chain of Thought."""
    consulta = estado["messages"][-1].content
    contexto = estado.get("contexto_legal", "")

    from agent.prompts import FORMATO_RESPUESTA_COT

    # Anonimiza PII antes de enviar a LangSmith
    consulta_anonima = anonimizar_pii(consulta)

    prompt_usuario = f"""Consulta del trabajador: {consulta_anonima}

Normativa relevante recuperada:
{contexto}

{FORMATO_RESPUESTA_COT}

Sigue el razonamiento paso a paso antes de responder."""

    respuesta = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=prompt_usuario)
    ])

    return {"messages": [respuesta]}


def nodo_fuera_ambito(estado: EstadoAgente) -> dict:
    """Responde cuando la consulta está fuera del ámbito laboral."""
    respuesta_texto = (
        "Lo siento, tu consulta no parece estar relacionada con "
        "derecho laboral español, que es mi ámbito de especialización.\n\n"
        "Puedo ayudarte con dudas sobre:\n"
        "- Permisos y vacaciones\n"
        "- Despidos e indemnizaciones\n"
        "- Bajas médicas\n"
        "- Salario y nómina\n"
        "- Contratos de trabajo\n"
        "- Prestaciones por desempleo\n\n"
        "Para otras materias jurídicas, te recomiendo consultar "
        "con un profesional especializado."
    )
    from langchain_core.messages import AIMessage
    return {"messages": [AIMessage(content=respuesta_texto)]}


# ── Condiciones de enrutamiento ───────────────────────────────────
def decidir_ruta(estado: EstadoAgente) -> str:
    if estado.get("dentro_ambito"):
        return "clasificar"
    return "fuera_ambito"


# ── Construcción del grafo ────────────────────────────────────────
def crear_agente():
    grafo = StateGraph(EstadoAgente)

    grafo.add_node("verificar", nodo_verificar)
    grafo.add_node("clasificar", nodo_clasificar)
    grafo.add_node("buscar", nodo_buscar)
    grafo.add_node("generar", nodo_generar)
    grafo.add_node("fuera_ambito", nodo_fuera_ambito)

    grafo.set_entry_point("verificar")

    grafo.add_conditional_edges(
        "verificar",
        decidir_ruta,
        {
            "clasificar": "clasificar",
            "fuera_ambito": "fuera_ambito"
        }
    )

    grafo.add_edge("clasificar", "buscar")
    grafo.add_edge("buscar", "generar")
    grafo.add_edge("generar", END)
    grafo.add_edge("fuera_ambito", END)

    return grafo.compile()


agente = crear_agente()