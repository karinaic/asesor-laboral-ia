import re

DISCLAIMER = (
    "\n\n---\n"
    "⚠️ *Esta información es orientativa y no constituye asesoramiento "
    "jurídico profesional. Para tu caso concreto, consulta con un "
    "abogado laboralista colegiado.*"
)

FRASES_BLOQUEADAS = [
    "como abogado te digo",
    "te garantizo legalmente",
    "puedes demandar sin problema",
    "ganarás el juicio",
    "tienes garantizado",
    "legalmente te corresponde sin duda"
]


def verificar_output(respuesta: str) -> str:
    """
    Verifica y corrige la respuesta antes de mostrarla al usuario.
    1. Bloquea frases que simulan autoridad jurídica.
    2. Garantiza que el disclaimer esté presente.
    3. Verifica que haya alguna referencia legal.
    """
    respuesta_lower = respuesta.lower()

    # Bloquear frases de autoridad jurídica
    for frase in FRASES_BLOQUEADAS:
        if frase in respuesta_lower:
            respuesta = respuesta + (
                "\n\n⚠️ Nota: Este sistema proporciona información "
                "orientativa, no asesoramiento jurídico vinculante."
            )
            break

    # Garantizar disclaimer
    tiene_disclaimer = any(p in respuesta_lower for p in [
        "orientativa", "asesoramiento jurídico", "abogado laboralista"
    ])
    if not tiene_disclaimer:
        respuesta += DISCLAIMER

    # Avisar si no hay referencia legal
    tiene_referencia_legal = bool(
        re.search(r"art[íi]culo\s*\d+|art\.\s*\d+|et\b|lgss|lprl", respuesta_lower)
    )
    if not tiene_referencia_legal:
        respuesta += (
            "\n\n📌 *No se encontró un artículo legal específico para "
            "esta consulta. Te recomendamos verificar en fuentes oficiales "
            "como BOE.es o consultar con un profesional.*"
        )

    return respuesta