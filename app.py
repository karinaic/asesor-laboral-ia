from guardrails.rate_limiter import rate_limiter
from guardrails.rag_defense import verificar_fragmentos_rag, sanitizar_contexto
import streamlit as st
import time
from langchain_core.messages import HumanMessage
from agent.graph import agente
from guardrails.input_rails import verificar_input
from guardrails.output_rails import verificar_output
from ethics.audit_log import registrar_consulta, obtener_estadisticas_audit
from ethics.explicabilidad import generar_explicacion, formatear_explicacion_usuario
from ethics.eu_ai_act import generar_informe_cumplimiento
from dotenv import load_dotenv

load_dotenv()

# ── Configuracion ─────────────────────────────────────────────────
st.set_page_config(
    page_title="Asesor Laboral IA",
    page_icon="⚖️",
    layout="centered"
)

# ── Cabecera ──────────────────────────────────────────────────────
st.title("⚖️ Asesor Laboral IA")
st.caption(
    "Resuelve tus dudas sobre derecho laboral español basándose "
    "en la normativa vigente. Disponible 24/7, completamente gratuito."
)
st.info(
    "💡 Puedes preguntarme sobre permisos, vacaciones, despidos, "
    "bajas médicas, salario, contratos o prestaciones por desempleo.",
    icon="ℹ️"
)
st.divider()
# ── Consentimiento GDPR ───────────────────────────────────────────
if "consentimiento" not in st.session_state:
    st.session_state.consentimiento = False

if not st.session_state.consentimiento:
    st.warning("⚠️ Antes de continuar, necesitamos tu consentimiento.")
    with st.container(border=True):
        st.markdown("""
        **Información sobre el tratamiento de datos (GDPR)**

        Este sistema procesa tus consultas laborales para ofrecerte información
        orientativa basada en la normativa española vigente.

        - Tus consultas se **anonimizan automáticamente** antes de procesarse
        - **No almacenamos datos personales** identificables entre sesiones
        - Las respuestas se registran en un **log de auditoría anonimizado**
        - Puedes ejercer tus derechos ARCO contactando con el responsable del sistema

        **Clasificación EU AI Act:** Sistema de Riesgo Limitado — Art. 50
        """)
        consentimiento = st.checkbox(
            "He leído y acepto el tratamiento de mis datos según lo descrito"
        )
        if st.button("Continuar", disabled=not consentimiento):
            st.session_state.consentimiento = True
            st.rerun()
    st.stop()

# ── Session ID para rate limiting ────────────────────────────────
if "session_id" not in st.session_state:
    import hashlib, time as t
    st.session_state.session_id = hashlib.sha256(
        str(t.time()).encode()
    ).hexdigest()[:16]


# ── Historial ─────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "bienvenida_mostrada" not in st.session_state:
    st.session_state.bienvenida_mostrada = False

if not st.session_state.bienvenida_mostrada:
    with st.chat_message("assistant"):
        st.markdown(
            "¡Hola! Soy tu asistente de derecho laboral español. "
            "Estoy aquí para ayudarte a entender tus derechos como trabajador.\n\n"
            "¿Cuál es tu consulta?"
        )
    st.session_state.bienvenida_mostrada = True

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("explicacion"):
            with st.expander("📚 Ver fuentes consultadas"):
                st.markdown(msg["explicacion"])
        if msg.get("categoria"):
            st.caption(f"📂 Categoría: {msg['categoria']}")

# ── Input ─────────────────────────────────────────────────────────
if prompt := st.chat_input("Escribe tu consulta laboral..."):

    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Rate limiting
    limite = rate_limiter.verificar_limite(
        st.session_state.session_id, prompt
    )
    if not limite["permitido"]:
        with st.chat_message("assistant"):
            st.warning(limite["mensaje"])
        st.session_state.messages.append({
            "role": "assistant", "content": limite["mensaje"]
        })
        st.stop()

    validacion = verificar_input(prompt)

    if not validacion["permitido"]:
        respuesta = validacion["mensaje"]
        with st.chat_message("assistant"):
            st.markdown(respuesta)
        st.session_state.messages.append({
            "role": "assistant", "content": respuesta
        })
        registrar_consulta(
            consulta=prompt, respuesta=respuesta, categoria="bloqueado",
            guardarail_entrada=validacion,
            guardarail_salida={"tiene_cita": False, "tiene_disclaimer": False}
        )

    else:
        with st.chat_message("assistant"):
            with st.spinner("Consultando normativa laboral..."):
                try:
                    inicio = time.time()
                    resultado = agente.invoke({
                        "messages": [HumanMessage(content=prompt)],
                        "categoria": "",
                        "contexto_legal": "",
                        "dentro_ambito": False
                    })
                    tiempo_ms = (time.time() - inicio) * 1000
                    respuesta_raw = resultado["messages"][-1].content
                    categoria = resultado.get("categoria", "")
                    respuesta = verificar_output(respuesta_raw)

                    # Explicabilidad
                    from rag.vectorstore_pinecone import buscar_fragmentos_pinecone
                    fragmentos = buscar_fragmentos_pinecone(prompt, k=6)
                    explicacion_dict = generar_explicacion(prompt, fragmentos, respuesta)
                    explicacion_texto = formatear_explicacion_usuario(explicacion_dict)

                    st.markdown(respuesta)
                    with st.expander("📚 Ver fuentes consultadas"):
                        st.markdown(explicacion_texto)
                    if categoria:
                        st.caption(f"📂 Categoría detectada: {categoria}")

                    # Auditoria
                    registrar_consulta(
                        consulta=prompt,
                        respuesta=respuesta,
                        categoria=categoria,
                        guardarail_entrada={"permitido": True},
                        guardarail_salida={
                            "tiene_cita": "art" in respuesta.lower(),
                            "tiene_disclaimer": "orientativa" in respuesta.lower()
                        },
                        tiempo_respuesta_ms=tiempo_ms
                    )

                except Exception as e:
                    respuesta = f"Lo siento, ha ocurrido un error. Por favor, inténtalo de nuevo.\n\n*Error: {str(e)}*"
                    explicacion_texto = ""
                    st.markdown(respuesta)

        st.session_state.messages.append({
            "role": "assistant",
            "content": respuesta,
            "explicacion": explicacion_texto,
            "categoria": categoria if 'categoria' in dir() else ""
        })

# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("ℹ️ Sobre este asistente")
    st.markdown(
        "Este asistente usa **IA Generativa** con recuperación "
        "de normativa legal (RAG) para responder consultas laborales.\n\n"
        "**Tecnologías:**\n"
        "- Claude Sonnet (Anthropic)\n"
        "- LangGraph + LangSmith\n"
        "- Pinecone + BM25 + Reranker\n"
        "- Streamlit"
    )
    st.divider()
    st.markdown("**Ámbito de consultas:**")
    temas = [
        "✅ Permisos retribuidos",
        "✅ Vacaciones y jornada",
        "✅ Despidos e indemnizaciones",
        "✅ Bajas médicas",
        "✅ Prestaciones por desempleo",
        "✅ Contratos de trabajo",
        "✅ Salario y nómina",
        "✅ Excedencias",
    ]
    for tema in temas:
        st.markdown(tema)
    st.divider()

    # Panel de cumplimiento EU AI Act
    with st.expander("🏛️ Cumplimiento regulatorio"):
        st.markdown("**Clasificación EU AI Act:** Riesgo Limitado")
        st.markdown("**GDPR:** Consultas anonimizadas, sin datos personales")
        st.markdown("**Transparencia:** Sistema identificado siempre como IA")

    # Estadisticas de auditoria
    with st.expander("📊 Estadísticas de uso"):
        stats = obtener_estadisticas_audit()
        if "error" not in stats:
            st.metric("Total consultas", stats["total_consultas"])
            st.metric("Con cita legal", stats["respuestas_con_cita_legal"])
            st.metric("Con disclaimer", stats["respuestas_con_disclaimer"])
            st.metric("Tiempo medio", stats["tiempo_medio_respuesta_ms"])
        else:
            st.caption("Sin datos todavía.")

    st.divider()
    if st.button("🗑️ Limpiar conversación"):
        st.session_state.messages = []
        st.session_state.bienvenida_mostrada = False
        st.rerun()