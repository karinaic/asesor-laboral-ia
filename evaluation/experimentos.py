"""
Sistema de experimentos para comparar configuraciones del RAG.
Permite medir el impacto de cambiar chunk_size, modelo de embeddings, k, etc.
"""
from evaluation.langsmith_eval import ejecutar_evaluacion
import json
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


EXPERIMENTOS = [
    {
        "nombre": "baseline",
        "descripcion": "Configuracion actual — chunk 300, k=10, reranker",
        "chunk_size": 300,
        "chunk_overlap": 50,
        "k_retrieval": 10,
        "top_k_reranker": 4,
        "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"
    },
    {
        "nombre": "chunk_grande",
        "descripcion": "Chunks mas grandes — chunk 600, k=10, reranker",
        "chunk_size": 600,
        "chunk_overlap": 100,
        "k_retrieval": 10,
        "top_k_reranker": 4,
        "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"
    },
    {
        "nombre": "mas_contexto",
        "descripcion": "Mas fragmentos al LLM — chunk 300, k=15, reranker top 6",
        "chunk_size": 300,
        "chunk_overlap": 50,
        "k_retrieval": 15,
        "top_k_reranker": 6,
        "embeddings": "paraphrase-multilingual-MiniLM-L12-v2"
    },
]


def guardar_resultados(experimento: dict, resultados):
    """Guarda los resultados de cada experimento en disco."""
    os.makedirs("evaluation/resultados", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    path = f"evaluation/resultados/{experimento['nombre']}_{timestamp}.json"

    resumen = {
        "experimento": experimento["nombre"],
        "descripcion": experimento["descripcion"],
        "timestamp": timestamp,
        "configuracion": {
            "chunk_size": experimento["chunk_size"],
            "chunk_overlap": experimento["chunk_overlap"],
            "k_retrieval": experimento["k_retrieval"],
            "top_k_reranker": experimento["top_k_reranker"],
            "embeddings": experimento["embeddings"]
        }
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=2)

    print(f"Resultados guardados en: {path}")
    return path


def ejecutar_experimento(nombre_experimento: str = "baseline"):
    """Ejecuta un experimento especifico por nombre."""
    exp = next((e for e in EXPERIMENTOS if e["nombre"] == nombre_experimento), None)

    if not exp:
        print(f"Experimento '{nombre_experimento}' no encontrado.")
        print(f"Disponibles: {[e['nombre'] for e in EXPERIMENTOS]}")
        return

    print(f"\n{'='*50}")
    print(f"Experimento: {exp['nombre']}")
    print(f"Descripcion: {exp['descripcion']}")
    print(f"{'='*50}\n")

    experiment_name = f"{exp['nombre']}-chunk{exp['chunk_size']}-k{exp['k_retrieval']}"
    resultados = ejecutar_evaluacion(experiment_name)
    guardar_resultados(exp, resultados)

    return resultados


def comparar_experimentos():
    """Muestra un resumen de todos los experimentos guardados."""
    results_dir = "evaluation/resultados"
    if not os.path.exists(results_dir):
        print("No hay experimentos guardados todavia.")
        return

    archivos = [f for f in os.listdir(results_dir) if f.endswith(".json")]
    if not archivos:
        print("No hay resultados guardados.")
        return

    print("\n=== COMPARATIVA DE EXPERIMENTOS ===\n")
    for archivo in sorted(archivos):
        with open(os.path.join(results_dir, archivo)) as f:
            data = json.load(f)
        print(f"Experimento: {data['experimento']}")
        print(f"  Descripcion: {data['descripcion']}")
        print(f"  Chunk size: {data['configuracion']['chunk_size']}")
        print(f"  K retrieval: {data['configuracion']['k_retrieval']}")
        print(f"  Timestamp: {data['timestamp']}")
        print()


if __name__ == "__main__":
    import sys
    nombre = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    ejecutar_experimento(nombre)