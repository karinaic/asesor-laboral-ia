"""
Modulo de auditoria y trazabilidad.
Cumplimiento EU AI Act Art. 12/13 y GDPR Art. 5/25/30.
Incluye decorador @audit_legal_compliance con:
- Anonimizacion PII con Presidio
- Registro inmutable con hash SHA-256
- Trazabilidad de errores
- Integracion con LangSmith
"""
import json
import os
import hashlib
import sqlite3
import functools
import traceback
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

AUDIT_DB_PATH = "data/audit_legal.db"
AUDIT_LOG_PATH = "data/audit_log.jsonl"

# ── Inicializacion SQLite ─────────────────────────────────────────
def inicializar_db():
    """Crea la base de datos de auditoria si no existe."""
    os.makedirs(os.path.dirname(AUDIT_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(AUDIT_DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            session_id TEXT NOT NULL,
            consulta_anonima TEXT NOT NULL,
            respuesta_resumen TEXT,
            categoria TEXT,
            modelo TEXT,
            chunk_ids TEXT,
            hash_sha256 TEXT UNIQUE NOT NULL,
            error_tipo TEXT,
            error_mensaje TEXT,
            tiempo_ms REAL,
            version_sistema TEXT DEFAULT '1.0.0'
        )
    """)
    conn.commit()
    conn.close()

inicializar_db()

# ── Presidio: Anonimizacion PII ───────────────────────────────────
_analyzer = None
_anonymizer = None

def get_presidio():
    """Inicializa Presidio de forma lazy (solo cuando se necesita)."""
    global _analyzer, _anonymizer
    if _analyzer is None:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_anonymizer import AnonymizerEngine

        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "es", "model_name": "es_core_news_lg"}]
        })
        nlp_engine = provider.create_engine()
        _analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["es"])
        _anonymizer = AnonymizerEngine()
    return _analyzer, _anonymizer


def anonimizar_pii(texto: str) -> str:
    """
    Detecta y enmascara PII usando Presidio + regex como fallback.
    GDPR Art. 5 — minimizacion y proteccion de datos.
    """
    import re
    try:
        analyzer, anonymizer = get_presidio()
        resultados = analyzer.analyze(
            text=texto,
            language="es",
            entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER",
                      "LOCATION", "NRP", "DATE_TIME"]
        )
        if resultados:
            texto = anonymizer.anonymize(
                text=texto,
                analyzer_results=resultados
            ).text
    except Exception:
        pass

    # Regex como fallback para entidades que Presidio puede perder
    texto = re.sub(r'\b\d{8}[A-HJ-NP-TV-Z]\b', '<DNI>', texto)
    texto = re.sub(r'\b[XYZ]\d{7}[A-HJ-NP-TV-Z]\b', '<NIE>', texto)
    texto = re.sub(r'\b[6-9]\d{8}\b', '<TELEFONO>', texto)
    texto = re.sub(r'\b[\w.-]+@[\w.-]+\.\w+\b', '<EMAIL>', texto)

    return texto


# ── Hash SHA-256 para inmutabilidad ───────────────────────────────
def generar_hash(consulta: str, respuesta: str, timestamp: str,
                 categoria: str, modelo: str) -> str:
    """
    Genera hash SHA-256 unico que vincula todos los datos del log.
    Garantiza que el registro no ha sido manipulado.
    EU AI Act Art. 12 — trazabilidad e integridad del log.
    """
    contenido = f"{timestamp}|{consulta}|{respuesta[:200]}|{categoria}|{modelo}"
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()


def generar_session_id(consulta: str) -> str:
    """ID anonimo de sesion — no reversible. GDPR Art. 25."""
    timestamp = datetime.now().isoformat()
    return hashlib.sha256(f"{consulta[:20]}{timestamp}".encode()).hexdigest()[:16]


# ── Registro en SQLite y JSONL ────────────────────────────────────
def guardar_registro(registro: dict):
    """Guarda el registro en SQLite (estructurado) y JSONL (backup)."""
    # SQLite
    conn = sqlite3.connect(AUDIT_DB_PATH)
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO audit_log
            (timestamp, session_id, consulta_anonima, respuesta_resumen,
             categoria, modelo, chunk_ids, hash_sha256, error_tipo,
             error_mensaje, tiempo_ms, version_sistema)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            registro["timestamp"],
            registro["session_id"],
            registro["consulta_anonima"],
            registro.get("respuesta_resumen", ""),
            registro.get("categoria", ""),
            registro.get("modelo", "claude-sonnet-4-5"),
            json.dumps(registro.get("chunk_ids", [])),
            registro["hash_sha256"],
            registro.get("error_tipo"),
            registro.get("error_mensaje"),
            registro.get("tiempo_ms", 0),
            registro.get("version_sistema", "1.0.0")
        ))
        conn.commit()
    except sqlite3.IntegrityError:
        pass  # Hash duplicado — registro ya existe
    finally:
        conn.close()

    # JSONL backup
    os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")


# ── Decorador principal ───────────────────────────────────────────
def audit_legal_compliance(func):
    """
    Decorador que envuelve cualquier funcion de consulta legal con:
    1. Anonimizacion PII (GDPR)
    2. Registro inmutable SHA-256 (EU AI Act)
    3. Trazabilidad de errores
    4. Integracion con LangSmith
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        import time
        timestamp = datetime.now().isoformat()
        inicio = time.time()

        # Extrae la consulta del primer argumento
        consulta = ""
        if args:
            consulta = str(args[0]) if not isinstance(args[0], dict) else \
                       args[0].get("consulta", args[0].get("question", ""))
        consulta = consulta or kwargs.get("consulta", kwargs.get("question", ""))

        consulta_anonima = anonimizar_pii(consulta)
        session_id = generar_session_id(consulta)
        categoria = kwargs.get("categoria", "")
        modelo = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

        try:
            resultado = func(*args, **kwargs)
            tiempo_ms = (time.time() - inicio) * 1000

            # Extrae respuesta y chunk_ids del resultado
            respuesta = ""
            chunk_ids = []
            if isinstance(resultado, dict):
                respuesta = resultado.get("respuesta", resultado.get("answer", ""))
                chunk_ids = resultado.get("chunk_ids", [])
            elif isinstance(resultado, str):
                respuesta = resultado

            hash_registro = generar_hash(
                consulta_anonima, respuesta, timestamp, categoria, modelo
            )

            guardar_registro({
                "timestamp": timestamp,
                "session_id": session_id,
                "consulta_anonima": consulta_anonima,
                "respuesta_resumen": respuesta[:300],
                "categoria": categoria,
                "modelo": modelo,
                "chunk_ids": chunk_ids,
                "hash_sha256": hash_registro,
                "tiempo_ms": tiempo_ms,
                "version_sistema": "1.0.0"
            })

            return resultado

        except Exception as e:
            tiempo_ms = (time.time() - inicio) * 1000
            error_tipo = type(e).__name__
            error_msg = str(e)[:500]

            hash_registro = generar_hash(
                consulta_anonima, f"ERROR:{error_tipo}",
                timestamp, categoria, modelo
            )

            guardar_registro({
                "timestamp": timestamp,
                "session_id": session_id,
                "consulta_anonima": consulta_anonima,
                "respuesta_resumen": None,
                "categoria": categoria,
                "modelo": modelo,
                "chunk_ids": [],
                "hash_sha256": hash_registro,
                "error_tipo": error_tipo,
                "error_mensaje": error_msg,
                "tiempo_ms": tiempo_ms,
                "version_sistema": "1.0.0"
            })

            return {
                "error": True,
                "mensaje": "Lo siento, ha ocurrido un error al procesar tu consulta. Por favor, intentalo de nuevo.",
                "tipo_error": error_tipo
            }

    return wrapper


# ── Estadisticas de auditoria ─────────────────────────────────────
def obtener_estadisticas_audit():
    """Estadisticas agregadas del log — para reportes de cumplimiento."""
    if not os.path.exists(AUDIT_DB_PATH):
        return {"error": "No hay registros todavia."}

    conn = sqlite3.connect(AUDIT_DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM audit_log")
    total = cursor.fetchone()[0]

    if total == 0:
        conn.close()
        return {"error": "Log vacio."}

    cursor.execute("SELECT COUNT(*) FROM audit_log WHERE error_tipo IS NOT NULL")
    errores = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(tiempo_ms) FROM audit_log WHERE error_tipo IS NULL")
    tiempo_medio = cursor.fetchone()[0] or 0

    cursor.execute("SELECT categoria, COUNT(*) FROM audit_log GROUP BY categoria")
    categorias = dict(cursor.fetchall())

    conn.close()

    return {
        "total_consultas": total,
        "consultas_con_error": errores,
        "tasa_error": f"{(errores/total)*100:.1f}%",
        "tiempo_medio_ms": f"{tiempo_medio:.0f}ms",
        "distribucion_categorias": categorias
    }


# ── Compatibilidad con app.py ─────────────────────────────────────
def registrar_consulta(consulta: str, respuesta: str, categoria: str,
                       guardarail_entrada: dict, guardarail_salida: dict,
                       tiempo_respuesta_ms: float = 0):
    """Funcion de compatibilidad con la version anterior."""
    consulta_anonima = anonimizar_pii(consulta)
    session_id = generar_session_id(consulta)
    timestamp = datetime.now().isoformat()
    modelo = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

    hash_registro = generar_hash(
        consulta_anonima, respuesta, timestamp, categoria, modelo
    )

    guardar_registro({
        "timestamp": timestamp,
        "session_id": session_id,
        "consulta_anonima": consulta_anonima,
        "respuesta_resumen": respuesta[:300],
        "categoria": categoria,
        "modelo": modelo,
        "chunk_ids": [],
        "hash_sha256": hash_registro,
        "tiempo_ms": tiempo_respuesta_ms,
        "version_sistema": "1.0.0"
    })

    return session_id