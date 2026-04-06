from langsmith import Client
from langsmith.evaluation import evaluate
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv
import os

load_dotenv()

client = Client()
llm = ChatAnthropic(model="claude-sonnet-4-5", max_tokens=1000)


# ── Dataset de evaluacion ─────────────────────────────────────────
DATASET_NAME = "asesor-laboral-eval"

EJEMPLOS = [
    {
        "input": "¿Cuantos dias de vacaciones tengo al ano?",
        "output": "Tienes derecho a un minimo de 30 dias naturales de vacaciones anuales retribuidas segun el Art. 38.1 del Estatuto de los Trabajadores."
    },
    {
        "input": "¿Cuantos dias de permiso tengo por fallecimiento de mi madre?",
        "output": "Tienes derecho a 2 dias de permiso retribuido por fallecimiento de familiar de primer grado segun el Art. 37.3.a ET, ampliables a 4 si necesitas desplazamiento."
    },
    {
        "input": "¿Que indemnizacion me corresponde si me despiden improcedentemente?",
        "output": "Te corresponden 33 dias de salario por ano trabajado con un maximo de 24 mensualidades segun el Art. 56 ET."
    },
    {
        "input": "¿Cuanto cobro durante una baja medica?",
        "output": "Durante los primeros 3 dias no hay prestacion salvo mejora por convenio. Del dia 4 al 20 cobras el 60% de tu base reguladora. A partir del dia 21 cobras el 75% segun la Ley General de la Seguridad Social."
    },
    {
        "input": "¿Puedo pedir una excedencia voluntaria?",
        "output": "Si, tienes derecho a excedencia voluntaria entre 4 meses y 5 anos si llevas al menos un ano en la empresa segun el Art. 46.2 ET."
    },
    {
        "input": "¿Cuantos dias de permiso tengo por nacimiento de mi hijo?",
        "output": "Tienes derecho a 16 semanas de permiso por nacimiento, de las cuales 6 son obligatorias e inmediatas al parto segun el Art. 48 ET."
    },
    {
        "input": "¿Que es el despido objetivo?",
        "output": "El despido objetivo esta regulado en el Art. 52 ET y se produce por causas economicas, tecnicas, organizativas o de produccion. La indemnizacion es de 20 dias por ano con un maximo de 12 mensualidades."
    },
    {
        "input": "¿Tengo derecho a vacaciones si estoy de baja medica?",
        "output": "Si, si las vacaciones coinciden con una incapacidad temporal tienes derecho a disfrutarlas en fecha distinta segun el Art. 38.3 ET."
    },
]


def crear_dataset():
    """Crea o actualiza el dataset de evaluacion en LangSmith."""
    datasets = list(client.list_datasets(dataset_name=DATASET_NAME))

    if datasets:
        print(f"Dataset '{DATASET_NAME}' ya existe.")
        return datasets[0]

    dataset = client.create_dataset(
        dataset_name=DATASET_NAME,
        description="Dataset de evaluacion para el Asesor Laboral IA"
    )

    client.create_examples(
        inputs=[{"question": e["input"]} for e in EJEMPLOS],
        outputs=[{"answer": e["output"]} for e in EJEMPLOS],
        dataset_id=dataset.id
    )

    print(f"Dataset '{DATASET_NAME}' creado con {len(EJEMPLOS)} ejemplos.")
    return dataset


def ejecutar_agente(inputs: dict) -> dict:
    """Funcion que ejecuta el agente para cada ejemplo del dataset."""
    from agent.graph import agente

    consulta = inputs["question"]
    resultado = agente.invoke({
        "messages": [HumanMessage(content=consulta)],
        "categoria": "",
        "contexto_legal": "",
        "dentro_ambito": False
    })
    respuesta = resultado["messages"][-1].content
    return {"answer": respuesta}


# ── Evaluadores LLM-as-Judge ──────────────────────────────────────
def evaluar_fidelidad(run, example) -> dict:
    """
    Evalua si la respuesta esta fundamentada en normativa legal real.
    LLM-as-Judge: el propio LLM puntua la fidelidad.
    """
    respuesta = run.outputs.get("answer", "")
    referencia = example.outputs.get("answer", "")

    prompt = f"""Eres un evaluador experto en derecho laboral espanol.

Respuesta de referencia (correcta):
{referencia}

Respuesta del sistema a evaluar:
{respuesta}

Evalua si la respuesta del sistema:
1. Menciona el articulo legal correcto
2. Da la informacion numerica correcta (dias, porcentajes, plazos)
3. No contradice la respuesta de referencia

Responde UNICAMENTE con un numero del 0 al 1:
- 1.0: completamente correcta y bien fundamentada
- 0.7: correcta pero sin cita legal exacta
- 0.5: parcialmente correcta
- 0.0: incorrecta o sin fundamentacion legal

Puntuacion:"""

    response = llm.invoke([HumanMessage(content=prompt)])
    try:
        score = float(response.content.strip().split()[0])
        score = max(0.0, min(1.0, score))
    except Exception:
        score = 0.0

    return {"key": "fidelidad_legal", "score": score}


def evaluar_disclaimer(run, example) -> dict:
    """Evalua si la respuesta incluye el disclaimer juridico."""
    respuesta = run.outputs.get("answer", "").lower()
    tiene_disclaimer = any(p in respuesta for p in [
        "orientativa", "asesoramiento juridico", "abogado laboralista"
    ])
    return {"key": "tiene_disclaimer", "score": 1.0 if tiene_disclaimer else 0.0}


def evaluar_cita_legal(run, example) -> dict:
    """Evalua si la respuesta cita algun articulo legal."""
    import re
    respuesta = run.outputs.get("answer", "")
    tiene_cita = bool(re.search(r"art[íi]culo\s*\d+|art\.\s*\d+|\bET\b|\bLGSS\b|\bLPRL\b", respuesta, re.IGNORECASE))
    return {"key": "cita_legal", "score": 1.0 if tiene_cita else 0.0}


def evaluar_longitud(run, example) -> dict:
    """Evalua si la respuesta tiene longitud adecuada."""
    respuesta = run.outputs.get("answer", "")
    longitud = len(respuesta)
    if longitud > 300:
        score = 1.0
    elif longitud > 150:
        score = 0.7
    else:
        score = 0.3
    return {"key": "longitud_adecuada", "score": score}


def ejecutar_evaluacion(experiment_name: str = None):
    """Ejecuta la evaluacion completa sobre el dataset."""
    dataset = crear_dataset()

    if not experiment_name:
        import datetime
        experiment_name = f"eval-{datetime.datetime.now().strftime('%Y%m%d-%H%M')}"

    print(f"\nEjecutando experimento: {experiment_name}")
    print("Esto puede tardar varios minutos...\n")

    resultados = evaluate(
        ejecutar_agente,
        data=DATASET_NAME,
        evaluators=[
            evaluar_fidelidad,
            evaluar_disclaimer,
            evaluar_cita_legal,
            evaluar_longitud,
        ],
        experiment_prefix=experiment_name,
        metadata={
            "modelo": "claude-sonnet-4-5",
            "embeddings": "paraphrase-multilingual-MiniLM-L12-v2",
            "chunk_size": 300,
            "retriever": "hibrido-BM25-semantico",
            "reranker": "cross-encoder/ms-marco-MiniLM-L-6-v2"
        }
    )

    print("\n=== RESULTADOS ===")
    print(f"Experimento: {experiment_name}")
    print(f"Ver resultados en: https://smith.langchain.com")

    return resultados


if __name__ == "__main__":
    ejecutar_evaluacion()