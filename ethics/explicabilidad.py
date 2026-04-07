"""
Modulo de explicabilidad de respuestas.
EU AI Act Art. 13 — transparencia e interpretabilidad.
"""
from langchain_core.documents import Document


def generar_explicacion(consulta: str, fragmentos_recuperados: list,
                        respuesta: str) -> dict:
    """
    Genera una explicacion de como el sistema llego a la respuesta.
    Muestra que fragmentos legales se usaron y su relevancia.
    """
    import re

    fuentes = []
    for i, frag in enumerate(fragmentos_recuperados):
        fuente = frag.metadata.get("fuente", "Desconocida")
        articulo = frag.metadata.get("articulo", "")
        tema = frag.metadata.get("tema", "general")

        fuentes.append({
            "orden": i + 1,
            "documento": fuente.replace(".pdf", "").replace("_", " ").title(),
            "articulo": articulo,
            "tema": tema,
            "fragmento_preview": frag.page_content[:150] + "..."
        })

    # Detecta articulos citados en la respuesta
    citas_en_respuesta = re.findall(
        r'Art[íi]culo\s+\d+[\w.]*|Art\.\s*\d+[\w.]*',
        respuesta, re.IGNORECASE
    )

    return {
        "consulta": consulta,
        "fuentes_consultadas": fuentes,
        "articulos_citados_en_respuesta": list(set(citas_en_respuesta)),
        "total_fragmentos_recuperados": len(fragmentos_recuperados),
        "explicacion": (
            f"El sistema consulto {len(fragmentos_recuperados)} fragmentos legales "
            f"de {len(set(f['documento'] for f in fuentes))} documentos diferentes. "
            f"Se identificaron {len(citas_en_respuesta)} referencias legales en la respuesta."
        )
    }


def formatear_explicacion_usuario(explicacion: dict) -> str:
    """
    Formatea la explicacion para mostrarla al usuario en la interfaz.
    """
    texto = "**Fuentes consultadas para esta respuesta:**\n\n"

    for fuente in explicacion["fuentes_consultadas"][:4]:
        texto += f"- **{fuente['documento']}**"
        if fuente["articulo"]:
            texto += f" — {fuente['articulo']}"
        texto += "\n"

    if explicacion["articulos_citados_en_respuesta"]:
        texto += f"\n**Artículos legales citados:** "
        texto += ", ".join(explicacion["articulos_citados_en_respuesta"])

    return texto