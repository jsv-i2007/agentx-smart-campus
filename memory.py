"""
Two layers of memory:

1. Short-term conversational memory (per session_id) - kept in-process, gives
   context-aware multi-turn conversations.
2. Long-term memory (persisted to memory_store.json) - remembers facts learned
   about a student across sessions (e.g. "prefers AI/ML events",
   "last asked about hostel grievance #G3").
"""
import json
import threading
from datetime import datetime
from config import DATA_DIR

_LOCK = threading.Lock()
_STORE_PATH = DATA_DIR / "memory_store.json"

# session_id -> list of {role, content}
_conversations = {}


def get_conversation(session_id):
    return _conversations.setdefault(session_id, [])


def append_turn(session_id, role, content):
    convo = get_conversation(session_id)
    convo.append({"role": role, "content": content})
    # keep last 20 turns to bound context size
    if len(convo) > 20:
        del convo[: len(convo) - 20]


def _load_store():
    with _LOCK:
        if not _STORE_PATH.exists():
            return {}
        return json.loads(_STORE_PATH.read_text() or "{}")


def _save_store(store):
    with _LOCK:
        _STORE_PATH.write_text(json.dumps(store, indent=2))


def remember_fact(student_id, fact):
    """Append a durable fact to a student's long-term memory."""
    store = _load_store()
    entry = store.setdefault(student_id, {"facts": []})
    entry["facts"].append({"fact": fact, "at": datetime.utcnow().isoformat() + "Z"})
    entry["facts"] = entry["facts"][-30:]  # cap
    _save_store(store)


def get_facts(student_id):
    store = _load_store()
    return store.get(student_id, {}).get("facts", [])
