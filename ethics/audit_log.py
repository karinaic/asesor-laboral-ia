"""
Modulo de auditoria y trazabilidad.
Cumplimiento EU AI Act — Art. 12 (Transparencia) y Art. 13 (Logging).
"""
import json
import os
import hashlib
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

AUDIT_LOG_PATH = "data/audit_log.jsonl"


def anonimizar_consulta(consulta: str) -> str:
    """
    Anonimiza datos personales de la consulta antes de guardarla.
    Cumplimiento GDPR Art. 5 — minimizacion de datos.
    """
    import re

    # Elimina nombres propios (patron simple)
    consulta = re.sub(r'\b[A-Z][a-z]+\s[A-Z][a-z]+\b', '[NOMBRE]', consulta)

    # Elimina DNI/NIE
    consulta = re.sub(r'\b\d{8}[A-Z]\b|\b[XYZ]\d{7}[A-Z]\b', '[DNI]', consulta)

    # Elimina numeros de telefono
    consulta = re.sub(r'\b[6-9]\d{8}\b', '[TELEFONO]', consulta)

    # Elimina emails
    consulta = re.sub(r'\b[\w.-]+@[\w.-]+\.\w+\b', '[EMAIL]', consulta)

    # Elimina nombres de empresas comunes (patron simple)
    consulta = re.sub(r'\b(empresa|compania|sociedad)\s+[A-Z][a-zA-Z\s]+\b',
                      '[EMPRESA]', consulta, flags=re.IGNORECASE)

    return consulta


def generar_id_sesion(consulta: str) -> str:
    """
    Genera un ID anonimo de sesion — no reversible a datos personales.
    Cumplimiento GDPR Art. 25 — privacidad por diseno.
    """
    timestamp = datetime.now().isoformat()
    hash_input = f"{consulta[:20]}{timestamp}"
    return hashlib.sha256(hash_input.encode()).hexdigest()[:16]


def registrar_consulta(consulta: str, respuesta: str, categoria: str,
                       guardarail_entrada: dict, guardarail_salida: dict,
                       tiempo_respuesta_ms: float = 0):
    """
    Registra cada consulta en el log de auditoria.
    EU AI Act Art. 12 — los sistemas de alto riesgo deben mantener logs.
    GDPR Art. 5 — los datos se minimizan y anonimizan antes de guardar.
    """
    os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)

    consulta_anonima = anonimizar_consulta(consulta)
    session_id = generar_id_sesion(consulta)

    entrada = {
        "timestamp": datetime.now().isoformat(),
        "session_id": session_id,
        "consulta_anonima": consulta_anonima,
        "categoria": categoria,
        "guardarail_entrada": {
            "permitido": guardarail_entrada.get("permitido", True),
            "motivo": guardarail_entrada.get("motivo")
        },
        "guardarail_salida": {
            "tiene_cita": guardarail_salida.get("tiene_cita", False),
            "tiene_disclaimer": guardarail_salida.get("tiene_disclaimer", False),
            "score_fidelidad": guardarail_salida.get("score_fidelidad", 0)
        },
        "longitud_respuesta": len(respuesta),
        "tiempo_respuesta_ms": tiempo_respuesta_ms,
        "modelo": "claude-sonnet-4-5",
        "version_sistema": "1.0.0"
    }

    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")

    return session_id


def obtener_estadisticas_audit():
    """
    Genera estadisticas agregadas del log de auditoria.
    Util para reportes de cumplimiento regulatorio.
    """
    if not os.path.exists(AUDIT_LOG_PATH):
        return {"error": "No hay registros de auditoria todavia."}

    registros = []
    with open(AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
        for linea in f:
            try:
                registros.append(json.loads(linea))
            except Exception:
                continue

    if not registros:
        return {"error": "Log vacio."}

    total = len(registros)
    bloqueados = sum(1 for r in registros if not r["guardarail_entrada"]["permitido"])
    con_cita = sum(1 for r in registros if r["guardarail_salida"]["tiene_cita"])
    con_disclaimer = sum(1 for r in registros if r["guardarail_salida"]["tiene_disclaimer"])
    tiempo_medio = sum(r.get("tiempo_respuesta_ms", 0) for r in registros) / total

    categorias = {}
    for r in registros:
        cat = r.get("categoria", "desconocida")
        categorias[cat] = categorias.get(cat, 0) + 1

    return {
        "total_consultas": total,
        "consultas_bloqueadas": bloqueados,
        "tasa_bloqueo": f"{(bloqueados/total)*100:.1f}%",
        "respuestas_con_cita_legal": f"{(con_cita/total)*100:.1f}%",
        "respuestas_con_disclaimer": f"{(con_disclaimer/total)*100:.1f}%",
        "tiempo_medio_respuesta_ms": f"{tiempo_medio:.0f}ms",
        "distribucion_categorias": categorias
    }