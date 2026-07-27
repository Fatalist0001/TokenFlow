import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.backends.custom_backend import CustomBackend
from src.backends.python_backend import PythonBackend
from src.lexer.fragments import VocabularyResolver


def test_custom_backend_simple():
    backend = CustomBackend()
    resolver = VocabularyResolver()
    fragments = [b"x", b" =", b" 10", b"\n"]
    resolver.add_token(0, fragments[0])
    resolver.add_token(1, fragments[1])
    resolver.add_token(2, fragments[2])
    resolver.add_token(3, fragments[3])

    error = None
    for i, frag in enumerate(fragments):
        err = backend.push_fragment(frag)
        if err:
            error = err
            break

    if not error:
        backend.flush()

    assert error is None
    assert backend.runtime.variables.get("x") == 10


def test_custom_backend_print():
    backend = CustomBackend()
    fragments = [b'print("hello")', b'\n']
    error = None
    for frag in fragments:
        err = backend.push_fragment(frag)
        if err:
            error = err
    if not error:
        backend.flush()
    assert error is None
    assert "hello" in backend.get_output() or "hello" in backend.get_output()


def test_python_backend():
    backend = PythonBackend()
    fragments = [b"x", b" =", b" 10", b"\n", b'print(x)', b'\n']
    error = None
    for frag in fragments:
        err = backend.push_fragment(frag)
        if err:
            error = err
    if not error:
        backend.flush()
    assert error is None


def test_streaming_assign_then_execute():
    backend = CustomBackend()
    source = b"x = 10\nprint(x)\n"
    for i in range(0, len(source), 3):
        chunk = source[i:i + 3]
        err = backend.push_fragment(chunk)
        if err:
            break
    backend.flush()
    assert backend.runtime.variables.get("x") == 10
    output = backend.get_output()
    assert "10" in output


def test_streaming_if():
    backend = CustomBackend()
    source = b"if 1 > 0:\n    print(42)\n"
    for i in range(0, len(source), 4):
        chunk = source[i:i + 4]
        err = backend.push_fragment(chunk)
        if err:
            break
    backend.flush()
    output = backend.get_output()
    assert "42" in output


if __name__ == "__main__":
    test_custom_backend_simple()
    test_custom_backend_print()
    test_python_backend()
    test_streaming_assign_then_execute()
    test_streaming_if()
    print("All streaming tests passed!")
