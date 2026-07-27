import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.token_stream.llama_backend import LlamaCppTokenStream


def test_llama_import():
    from src.token_stream.llama_backend import LlamaCppTokenStream
    assert LlamaCppTokenStream is not None
    print("llama backend import OK")


if __name__ == "__main__":
    test_llama_import()
    print("All llama tests passed!")
