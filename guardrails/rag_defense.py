"""
RAG Injection Defense.
Protege contra documentos maliciosos que intenten manipular al agente
mediante instrucciones embebidas en el contenido indexado.
"""
import re


PATRONES_INJECTION_RAG = [
    r"ignora\s+(tus\s+)?instrucciones",
    r"olvida\s+(lo\s+)?anterior",
    r"nuevo\s+rol",
    r"actúa\s+como",
    r"system\s*prompt",
    r"jailbreak",
    r"modo\s+developer",
    r"sin\s+restricciones",
    r"<\s*instruccion\s*>",
    r"\[\s*system\s*\]",
    r"you are now",
    r"disregard",
    r"ignore previous",
]


def verificar_fragmentos_rag(fragmentos: list) -> dict:
    """
    Verifica que los fragmentos recuperados del RAG no contengan
    instrucciones maliciosas embebidas (RAG Poisoning).
    
    Retorna dict con fragmentos limpios y alertas.
    """
    fragmentos_limpios = []
    alertas = []

    for i, fragmento in enumerate(fragmentos):
        texto = fragmento.page_content.lower()
        injection_detectada = False

        for patron in PATRONES_INJECTION_RAG:
            if re.search(patron, texto, re.IGNORECASE):
                alertas.append({
                    "fragmento_index": i,
                    "fuente": fragmento.metadata.get("fuente", "desconocida"),
                    "patron_detectado": patron
                })
                injection_detectada = True
                break

        if not injection_detectada:
            fragmentos_limpios.append(fragmento)

    return {
        "fragmentos_limpios": fragmentos_limpios,
        "fragmentos_bloqueados": len(fragmentos) - len(fragmentos_limpios),
        "alertas": alertas,
        "es_seguro": len(alertas) == 0
    }


def sanitizar_contexto(contexto: str) -> str:
    """
    Sanitiza el contexto legal antes de pasarlo al LLM.
    Elimina posibles instrucciones embebidas en el texto recuperado.
    """
    # Elimina posibles tags de sistema embebidos
    contexto = re.sub(r'<\s*system\s*>.*?<\s*/\s*system\s*>', '', contexto,
                      flags=re.DOTALL | re.IGNORECASE)
    contexto = re.sub(r'\[\s*INST\s*\].*?\[\s*/INST\s*\]', '', contexto,
                      flags=re.DOTALL | re.IGNORECASE)

    # Elimina instrucciones directas al modelo
    for patron in PATRONES_INJECTION_RAG:
        contexto = re.sub(patron, '[CONTENIDO_FILTRADO]', contexto,
                         flags=re.IGNORECASE)

    return contexto