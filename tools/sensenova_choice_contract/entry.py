"""Small opt-in entry point for an existing per-call NEBU bridge.
Root, profile and flag are operator-controlled, never part of request data.
"""
from pathlib import Path
try:
    from .nebu_senseqa import dispatch
    from .native_runner import make_native
except ImportError:
    from nebu_senseqa import dispatch
    from native_runner import make_native

def handle(question, root, profile, flag):
    return dispatch(question, Path(flag), lambda raw: make_native(root, profile)(raw))
