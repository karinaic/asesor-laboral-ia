import streamlit as st
from langchain_core.messages import HumanMessage
from agent.graph import agente
from guardrails.input_rails import verificar_input
from guardrails.output_rails import verificar_output
from dotenv import load_dotenv

load_dotenv()

# ── Configuración de la página ────────────────────────────────────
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

# ── Historial de conversación ─────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []

if "bienvenida_mostrada" not in st.session_state:
    st.session_state.bienvenida_mostrada = False

# Mensaje de bienvenida
if not st.session_state.bienvenida_mostrada:
    with st.chat_message("assistant"):
        st.markdown(
            "¡Hola! Soy tu asistente de derecho laboral español. "
            "Estoy aquí para ayudarte a entender tus derechos como trabajador.\n\n"
            "¿Cuál es tu consulta?"
        )
    st.session_state.bienvenida_mostrada = True

# Mostrar historial
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("fuente"):
            st.caption(f"📄 Fuente: {msg['fuente']}")

# ── Input del usuario ─────────────────────────────────────────────
if prompt := st.chat_input("Escribe tu consulta laboral..."):

    # Mostrar mensaje del usuario
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Guardarail de entrada
    validacion = verificar_input(prompt)

    if not validacion["permitido"]:
        respuesta = validacion["mensaje"]
        with st.chat_message("assistant"):
            st.markdown(respuesta)
        st.session_state.messages.append({
            "role": "assistant",
            "content": respuesta
        })

    else:
        # Llamada al agente
        with st.chat_message("assistant"):
            with st.spinner("Consultando normativa laboral..."):
                try:
                    resultado = agente.invoke({
                        "messages": [HumanMessage(content=prompt)],
                        "categoria": "",
                        "contexto_legal": "",
                        "dentro_ambito": False
                    })
                    respuesta_raw = resultado["messages"][-1].content
                    categoria = resultado.get("categoria", "")

                    # Guardarail de salida
                    respuesta = verificar_output(respuesta_raw)

                    st.markdown(respuesta)

                    if categoria:
                        st.caption(f"📂 Categoría detectada: {categoria}")

                except Exception as e:
                    respuesta = (
                        "Lo siento, ha ocurrido un error al procesar "
                        f"tu consulta. Por favor, inténtalo de nuevo.\n\n"
                        f"*Error: {str(e)}*"
                    )
                    st.markdown(respuesta)

        st.session_state.messages.append({
            "role": "assistant",
            "content": respuesta,
            "fuente": "Estatuto de los Trabajadores · BOE"
        })

# ── Sidebar ───────────────────────────────────────────────────────
with st.sidebar:
    st.header("ℹ️ Sobre este asistente")
    st.markdown(
        "Este asistente usa **IA Generativa** con recuperación "
        "de normativa legal (RAG) para responder consultas laborales.\n\n"
        "**Tecnologías:**\n"
        "- Claude Sonnet (Anthropic)\n"
        "- LangGraph\n"
        "- ChromaDB\n"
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
    if st.button("🗑️ Limpiar conversación"):
        st.session_state.messages = []
        st.session_state.bienvenida_mostrada = False
        st.rerun()