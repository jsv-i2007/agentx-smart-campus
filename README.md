# Smart Campus Multi-Agent Assistant — AgentX 2026

An autonomous multi-agent campus assistant bridging academics, events, and student services — with real retrieval-augmented policy answers and a physical ESP32 hardware security gate protecting private student data.

## Problem Statement Summary

Educational institutions run academics, placements, exams, events, and administrative processes across disconnected platforms, forcing students to manually navigate each one. This project is a working multi-agent AI system that acts as a unified campus assistant — dynamically routing requests to specialized agents, retrieving institutional policy through real vector search, executing actions across mock campus services (registrations, grievances, correction requests), and physically gating access to any individual student's private records behind a live ESP32 hardware check.

## Architecture Overview

```
User → Streamlit UI → FastAPI (/chat) → Orchestrator
                                             │
                     Aggregates tool schemas from all agents into one
                     catalog; Groq LLM dynamically decides which tool(s)
                     to call, in a loop, chaining results as needed
                                             │
        ┌───────────────┬────────────────────┼───────────────┬─────────────────┐
        ▼               ▼                    ▼               ▼                 ▼
  Academic Agent   Events Agent      Student Services    Knowledge Agent   Hardware Gate
                                          Agent            (FAISS RAG)     (ESP32, live)
        │               │                    │                  │                │
        └───────────────┴────────────────────┴──────────────────┘                │
                                  │                                                │
                        Local JSON flat files                          Every tool call touching
                     (students, courses, events,                       a specific student's data
                    attendance, grievances, etc.)                      is checked against this gate
```

**Routing:** `orchestrator.py` aggregates tool schemas from `academic_agent`, `events_agent`, `student_services_agent`, and `knowledge_agent` into one catalog. Groq's LLM is given the full set and, in an iterative loop, decides which tool(s) to call based on the user's query — genuine multi-agent tool-routing, not a fixed pipeline.

**RAG:** `knowledge_agent.py` embeds institutional policy documents (`data/docs/*.txt`) locally using `SentenceTransformer` (`all-MiniLM-L6-v2`), indexes them in FAISS, and performs real vector similarity search to pull only the most relevant chunks into context — genuine retrieval, not raw file dumping.

**Memory:** `memory.py` keeps short-term multi-turn conversation history per session, plus a long-term `memory_store.json` of durable facts learned about each student across sessions.

**Hardware security gate:** An ESP32 device streams a live, cryptographically signed heartbeat to the backend (`/api/iot/verify`). Each reading is signed with HMAC-SHA256 using a shared secret; the backend recomputes and verifies the signature before trusting the reading, rejecting any spoofed/tampered request with a 401. The orchestrator then checks this live, verified status before executing any tool that touches an individual student's private data (attendance, timetable, scholarships, grievances, registrations, etc.) — public information (event listings, hostel/library/transport info, policy Q&A) remains available regardless of gate status. If the ESP32 disconnects, the gate closes automatically after a 30-second heartbeat timeout, and private-data tool calls are blocked with a clear explanation instead of failing silently.

## Tech Stack

- **LLM:** Groq API (`llama-3.3-70b-versatile`), native tool/function calling
- **Embeddings & Vector Search:** FAISS, Sentence-Transformers (`all-MiniLM-L6-v2`), fully local
- **Backend & Orchestration:** Python, FastAPI, custom multi-agent tool-routing loop
- **Data Persistence:** Local JSON flat files (students, courses, attendance, exams, events, registrations, calendar entries, services, grievances)
- **Frontend:** Streamlit
- **Hardware:** ESP32 microcontroller streaming WiFi/presence telemetry over HTTP as a live security gate for private student data

## Repo Layout

```
project-root/
├── esp32_firmware/
│   └── telemetry_sketch.ino     # ESP32 firmware
├── agents/
│   ├── academic_agent.py
│   ├── events_agent.py
│   ├── student_services_agent.py
│   └── knowledge_agent.py
├── data/
│   ├── *.json                   # mock institutional data
│   └── docs/*.txt                # policy documents (RAG source)
├── main.py                      # FastAPI backend
├── orchestrator.py              # multi-agent routing loop
├── hardware_state.py            # shared ESP32 gate state
├── noise_security.py            # sensitive-action gate check
├── llm.py                       # Groq API wrapper
├── memory.py                    # short/long-term memory
├── config.py
├── app.py                       # Streamlit frontend
└── README.md
```

## Setup Instructions

### Software

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your API key and device secret
echo "GROQ_API_KEY=your_key_here" > .env
echo "DEVICE_SECRET=SUPER_SECRET_ESP32_KEY_123" >> .env

# 3. Start the backend (bind to all interfaces so the ESP32 can reach it)
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 4. In a separate terminal, start the frontend
streamlit run app.py
```

### ESP32 Hardware Gate

1. Open `esp32_firmware/telemetry_sketch.ino` in the Arduino IDE.
2. Update the WiFi SSID/password and the `serverName` IP (your PC's current IPv4, matching where `uvicorn` is running) at the top of the sketch.
3. Flash it to the ESP32 and power it on — it joins WiFi and starts POSTing telemetry to `/api/iot/verify` every 5 seconds.
4. **Verify the connection:** hit `GET http://localhost:8000/telemetry/status`. A connected device shows `"hardware_verified": true`.
5. The gate has a 30-second heartbeat timeout — if the ESP32 stops sending telemetry, the gate closes automatically.

**Running without the hardware:** the system is fully usable without a connected ESP32. Public queries (events, hostel/library/transport info, policy questions) work normally; any request touching a specific student's private data is correctly blocked with a clear explanation instead of failing.

## Demo Queries

**1. Policy & Academic RAG**
> "What are the attendance rules, and what's my eligibility status?"

Triggers `answer_from_docs` (FAISS retrieval) and `calc_attendance_eligibility`.

**2. Event Discovery & Registration**
> "Recommend upcoming workshops based on my interests and register me for the top one."

Triggers `recommend_events` followed by `register_event` — a full autonomous multi-step action.

**3. Hardware-Gated Action**
> "Submit an attendance correction request for my course."

Triggers `request_attendance_correction` — blocked automatically if the ESP32 is offline, demonstrating the live physical security layer.

## Requirements Satisfied

**Functional Requirements:** Natural language understanding · Multi-agent collaboration · Autonomous task planning · Agent-to-agent tool routing · Retrieval-Augmented Generation · Tool/function calling · Workflow orchestration · Context-aware conversations (multi-turn memory) · End-to-end workflow execution · Error handling and graceful fallback

**Mandatory AI Components:** Multi-Agent Architecture · RAG · Function/Tool Calling · Autonomous Planning · Multi-step Reasoning · Workflow Orchestration

**Stretch Goals Attempted:** Real-world hardware integration (live ESP32 security gate) · Long-term memory across sessions

## Status

All software — multi-agent tool routing, FAISS-based local RAG, JSON data read/writes, memory, and the hardware gate logic — is built and functionally verified. The hardware gate has been tested live: HMAC-signed telemetry from the ESP32 is cryptographically verified server-side, private-data tool calls are correctly blocked when the signature is invalid or the device is disconnected, and correctly permitted when a valid, fresh, verified heartbeat is present.
