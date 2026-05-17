_sessions = {}


def get(session_id):
    if session_id not in _sessions:
        _sessions[session_id] = {}
    return _sessions[session_id]


def clear(session_id):
    _sessions.pop(session_id, None)
