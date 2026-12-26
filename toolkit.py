"""The interface the test pages draw with, so the same pages run in the Streamlit and desktop apps.

Each app calls use() with an object or module that provides number_input, radio, answer, chart and the
other functions the pages call. `import toolkit as ui` then works like importing that object.
"""
import threading

_current = threading.local()  # Streamlit runs each session in its own thread


def use(backend):
    _current.backend = backend


def __getattr__(name):
    return getattr(getattr(_current, "backend", None), name)
