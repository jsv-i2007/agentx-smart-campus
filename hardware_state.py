"""
Shared in-memory state for the ESP32 hardware security gate.

This is the exact same logic that was working correctly inline in the
original main.py (heartbeat timeout, verified flag, etc.) - just moved into
its own module so both the FastAPI telemetry endpoints AND the multi-agent
orchestrator layer can read the live gate status without a circular import
between main.py and orchestrator.py.

Do not change the payload shape here - it must keep matching what the
ESP32 firmware / main.py's TelemetryPayload already send successfully.
"""
import time

TIMEOUT_SECONDS = 30.0  # Heartbeat timeout window (unchanged from original)

_state = {
    "device_id": "esp32_default",
    "verified": False,
    "last_noise": 0.0,
    "rssi": -50.0,
}
_last_seen = 0.0


def update(device_id: str, verified: bool, noise: float, rssi: float):
    """Called by the /telemetry and /api/iot/verify endpoints on every ESP32 POST."""
    global _last_seen, _state
    _last_seen = time.time()
    _state = {
        "device_id": device_id,
        "verified": verified,
        "last_noise": noise,
        "rssi": rssi,
    }


def get_status():
    """Called by /telemetry/status, and by the orchestrator before executing any tool."""
    now = time.time()
    is_active = (now - _last_seen) < TIMEOUT_SECONDS
    is_verified = is_active and _state.get("verified", False)
    return {
        "hardware_verified": is_verified,
        "active": is_active,
        "latest_state": _state,
        "seconds_since_heartbeat": round(now - _last_seen, 1) if _last_seen > 0 else 999.0,
    }
