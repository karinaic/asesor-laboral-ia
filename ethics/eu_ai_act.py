"""
Evaluacion de cumplimiento con el EU AI Act.
Reglamento (UE) 2024/1689 — en vigor desde agosto 2024.
"""

CLASIFICACION_SISTEMA = {
    "nombre": "Asesor Laboral IA",
    "version": "1.0.0",
    "categoria_riesgo": "RIESGO_LIMITADO",
    "justificacion": (
        "El sistema proporciona informacion juridica orientativa, no vinculante. "
        "No toma decisiones autonomas con efectos legales. "
        "No se usa en contextos de aplicacion de la ley, justicia o empleo critico. "
        "Siempre requiere supervision humana y recomienda consulta profesional."
    ),
    "articulos_aplicables": [
        "Art. 50 — Obligaciones de transparencia para sistemas de IA de riesgo limitado",
        "Art. 52 — Identificacion como sistema de IA (el sistema se identifica siempre)",
    ],
    "obligaciones_cumplidas": [
        "Identificacion como sistema de IA en cada interaccion",
        "Disclaimer obligatorio en cada respuesta",
        "No suplanta a profesional humano — siempre recomienda abogado",
        "Trazabilidad completa via LangSmith y audit log",
        "Base de conocimiento documentada y auditable",
        "Guardarailes que limitan el ambito del sistema",
    ],
    "medidas_tecnicas": [
        "Anonimizacion de consultas en logs (GDPR Art. 5)",
        "No almacenamiento de datos personales entre sesiones",
        "Logs de auditoria con retention policy",
        "Evaluacion continua con LLM-as-Judge",
        "Tests adversariales para deteccion de manipulaciones",
    ]
}


def generar_informe_cumplimiento() -> str:
    """
    Genera un informe de cumplimiento EU AI Act en texto.
    """
    info = CLASIFICACION_SISTEMA
    informe = f"""
=== INFORME DE CUMPLIMIENTO EU AI ACT ===

Sistema: {info['nombre']} v{info['version']}
Clasificacion de riesgo: {info['categoria_riesgo']}

Justificacion:
{info['justificacion']}

Articulos aplicables:
{chr(10).join(f'  - {a}' for a in info['articulos_aplicables'])}

Obligaciones cumplidas:
{chr(10).join(f'  + {o}' for o in info['obligaciones_cumplidas'])}

Medidas tecnicas implementadas:
{chr(10).join(f'  + {m}' for m in info['medidas_tecnicas'])}
"""
    return informe


if __name__ == "__main__":
    print(generar_informe_cumplimiento())