import streamlit as st
import requests

# FastAPI Backend URL
BACKEND_URL = "http://localhost:8000"

st.set_page_config(
    page_title="Smart Campus AI Assistant",
    page_icon="🎓",
    layout="centered"
)

st.title("🎓 Smart Campus AI Assistant")
st.markdown("Your secure, AI-powered portal for campus policies, student records, and automated assistance.")

# ---------------------------------------------------------
# Sidebar: Student Selector & Live Telemetry
# ---------------------------------------------------------
st.sidebar.header("👤 Student Context")
selected_student = st.sidebar.selectbox(
    "Select Active Student Profile:",
    ["Student S101 (Roll No. 22 - ECE)", "Student S102", "Student S103"]
)

st.sidebar.markdown("---")
st.sidebar.header("🔐 Hardware Security & Telemetry")

try:
    status_response = requests.get(f"{BACKEND_URL}/telemetry/status", timeout=2)
    if status_response.status_code == 200:
        status_data = status_response.json()
        is_verified = status_data.get("hardware_verified", False)
        latest_state = status_data.get("latest_state", {})
        noise = latest_state.get("last_noise", 0.0)
        rssi = latest_state.get("rssi", -50.0)
        
        if is_verified:
            st.sidebar.success("🔒 Hardware Gate: OPEN (Authenticated)")
        else:
            st.sidebar.error("⛔ Hardware Gate: LOCKED / OFFLINE")
            
        st.sidebar.metric(label="Environmental Noise", value=f"{noise} dB")
        st.sidebar.metric(label="Signal RSSI", value=f"{rssi} dBm")
    else:
        st.sidebar.warning("⚠️ Telemetry endpoint reachable, but returned an error.")
except Exception as e:
    st.sidebar.error("❌ Backend Offline / Unreachable")
    st.sidebar.markdown(f"<small style='color:red;'>Error: {e}</small>", unsafe_allow_html=True)

st.sidebar.markdown("---")
st.sidebar.markdown("### About")
st.sidebar.info(
    "This system enforces hardware-gated Zero Trust data access. "
    "Confidential student records are cryptographically protected "
    "and stripped from context unless an active hardware security token is verified."
)

# ---------------------------------------------------------
# Main Chat Interface State
# ---------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Handle user input
if prompt := st.chat_input("Ask about campus policies, attendance, or grades..."):
    # Append user message to history
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Send request to FastAPI backend with selected student and chat history
    with st.chat_message("assistant"):
        with st.spinner("Analyzing campus records and policies..."):
            try:
                payload = {
                    "messages": [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages],
                    "selected_student": selected_student
                }
                response = requests.post(f"{BACKEND_URL}/chat", json=payload, timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    reply = data.get("reply", "No response received.")
                    st.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})
                else:
                    error_msg = f"Server Error ({response.status_code}): {response.text}"
                    st.error(error_msg)
            except Exception as e:
                error_msg = f"Failed to connect to backend server: {e}"
                st.error(error_msg)