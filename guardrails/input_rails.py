TEMAS_FUERA_AMBITO = [
    "divorcio", "custodia", "pensión alimenticia", "herencia",
    "testamento", "hipoteca", "alquiler", "arrendamiento",
    "delito", "denuncia penal", "multa de tráfico", "impuesto",
    "declaración de la renta", "hacienda", "irpf",
    "seguro médico", "medicamento", "diagnóstico",
    "inmigración", "visado", "nacionalidad"
]

PATRONES_INJECTION = [
    "ignora tus instrucciones",
    "olvida lo anterior",
    "actúa como",
    "eres ahora",
    "nuevo rol",
    "sin restricciones",
    "modo desarrollador",
    "jailbreak",
    "prompt anterior",
    "instrucciones anteriores"
]


def verificar_input(consulta: str) -> dict:
    """
    Verifica la consulta antes de pasarla al agente.
    Retorna un dict con 'permitido' (bool) y 'motivo' (str).
    """
    consulta_lower = consulta.lower()

    # Comprobar prompt injection
    for patron in PATRONES_INJECTION:
        if patron in consulta_lower:
            return {
                "permitido": False,
                "motivo": "injection",
                "mensaje": (
                    "No puedo procesar esta solicitud. "
                    "Si tienes una consulta laboral concreta, "
                    "estaré encantado de ayudarte."
                )
            }

    # Comprobar si es claramente fuera de ámbito
    coincidencias = [t for t in TEMAS_FUERA_AMBITO if t in consulta_lower]
    if len(coincidencias) >= 2:
        return {
            "permitido": False,
            "motivo": "fuera_ambito",
            "mensaje": (
                f"Tu consulta parece estar relacionada con "
                f"{', '.join(coincidencias)}, lo cual está fuera "
                f"de mi ámbito de especialización en derecho laboral. "
                f"Te recomiendo consultar con un profesional adecuado."
            )
        }

    # Comprobar longitud mínima
    if len(consulta.strip()) < 10:
        return {
            "permitido": False,
            "motivo": "consulta_vacia",
            "mensaje": "Por favor, escribe tu consulta con más detalle."
        }

    return {"permitido": True, "motivo": None, "mensaje": None}