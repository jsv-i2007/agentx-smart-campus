"""
Presence/liveness check backing 'sensitive' agent actions
(attendance correction requests, security-flagged grievances).

For this proof-of-concept, presence is verified whenever the ESP32 device
has an active, verified heartbeat reaching the backend within the timeout
window defined in hardware_state.py - the same gate that already protects
general student-data access, applied here to sensitive write actions too.
"""
import hardware_state


def check_sensitive_access():
    status = hardware_state.get_status()
    if status["hardware_verified"]:
        return True, "Hardware security gate verified."
    return False, (
        "Sensitive action blocked: the hardware security gate is LOCKED/OFFLINE. "
        "Reconnect the ESP32 device and try again."
    )
