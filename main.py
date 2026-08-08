"""
FastAPI backend.

The ESP32 telemetry endpoints and gate-status logic below are unchanged in
behavior from the original working version - same payload shape, same
endpoints, same heartbeat timeout. Only the /chat endpoint is new: it now
routes through the real multi-agent orchestrator (agents + FAISS RAG +
memory) instead of stuffing all context into a single LLM call.
"""
import os
import re
import hmac
import hashlib
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import hardware_state
from orchestrator import chat_with_agent

app = FastAPI(title="Smart Campus AI Assistant API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Must match DEVICE_SECRET in the ESP32 firmware exactly.
DEVICE_SECRET = os.getenv("DEVICE_SECRET", "SUPER_SECRET_ESP32_KEY_123")


def verify_hmac(device_id: str, noise_level: float, timestamp: int, signature: str) -> bool:
    """
    Recomputes the HMAC-SHA256 the same way the ESP32 firmware does
    (device_id + rssi + timestamp, as whole-number strings) and compares
    it to the signature the device sent.
    """
    raw = f"{device_id}{int(noise_level)}{int(timestamp)}"
    expected = hmac.new(DEVICE_SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.lower())


# ---------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------
class TelemetryPayload(BaseModel):
    device_id: str = "esp32_default"
    verified: bool = True
    noise: float = 0.0
    rssi: float = -50.0


class ESP32Payload(BaseModel):
    """Matches the real ESP32 firmware's JSON payload exactly."""
    device_id: str
    noise_level: float
    timestamp: int
    signature: str


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    selected_student: str = "Student S101"


def extract_student_id(label: str) -> str:
    """
    app.py's dropdown sends labels like 'Student S101 (Roll No. 22 - ECE)'.
    Pull out the underlying student_id key used in students.json (e.g. 'S101').
    Falls back to the raw label if no S-number pattern is found.
    """
    match = re.search(r"S\d+", label)
    return match.group(0) if match else label


# ---------------------------------------------------------
# Telemetry & Status Endpoints (unchanged behavior from original)
# ---------------------------------------------------------
@app.post("/telemetry")
def receive_telemetry(payload: TelemetryPayload):
    hardware_state.update(payload.device_id, payload.verified, payload.noise, payload.rssi)
    return {"status": "success", "message": "Telemetry received successfully", "gate_open": payload.verified}


@app.post("/api/iot/verify")
def api_iot_verify(payload: ESP32Payload):
    is_valid = verify_hmac(payload.device_id, payload.noise_level, payload.timestamp, payload.signature)

    if not is_valid:
        print(f"⚠️ HMAC verification FAILED for device {payload.device_id}")
        hardware_state.update(payload.device_id, False, payload.noise_level, payload.noise_level)
        raise HTTPException(status_code=401, detail="Invalid signature")

    hardware_state.update(payload.device_id, True, payload.noise_level, payload.noise_level)
    return {"status": "success", "message": "Signature verified", "gate_open": True}


@app.get("/telemetry/status")
def get_telemetry_status():
    return hardware_state.get_status()


# ---------------------------------------------------------
# Chat Endpoint (Multi-Agent Orchestration + RAG + Memory + Security Gate)
# ---------------------------------------------------------
@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    status = hardware_state.get_status()
    is_hardware_verified = status["hardware_verified"]

    student_id = extract_student_id(request.selected_student)
    session_id = student_id  # one running session per student for this proof-of-concept
    user_query = request.messages[-1].content if request.messages else ""

    if not user_query:
        return {"reply": "I didn't receive a message to respond to.", "steps": [], "hardware_secured": is_hardware_verified}

    try:
        result = chat_with_agent(session_id, student_id, user_query, is_hardware_verified)
        return {
            "reply": result["response"],
            "steps": result["steps"],
            "hardware_secured": is_hardware_verified,
        }
    except Exception as e:
        print(f"❌ Chat endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def root():
    return {"message": "Smart Campus AI Assistant API is running."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)