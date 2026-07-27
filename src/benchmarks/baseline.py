import time
from typing import List, Optional

from src.lexer.fragments import TokenFragmentResolver, VocabularyResolver
from src.token_stream.stream import TokenEvent, TokenStream, ListTokenStream


class BaselineRunner:
    def __init__(self, vocab_resolver: Optional[TokenFragmentResolver] = None):
        self._resolver = vocab_resolver or VocabularyResolver()

    def run(self, token_ids: List[int]) -> dict:
        all_text = bytearray()
        for tid in token_ids:
            fragment = self._resolver.resolve(tid)
            if fragment:
                all_text.extend(fragment.data)
            else:
                all_text.extend(f"<UNK:{tid}>".encode())

        source = all_text.decode("utf-8", errors="replace")

        start = time.perf_counter_ns()
        try:
            compiled = compile(source, "<baseline>", "exec")
        except SyntaxError as e:
            return {
                "source": source,
                "error": str(e),
                "compile_time_ns": time.perf_counter_ns() - start,
                "exec_time_ns": 0,
                "total_time_ns": time.perf_counter_ns() - start,
                "output": "",
            }

        compile_time = time.perf_counter_ns() - start

        import io, sys
        old_stdout = sys.stdout
        captured = io.StringIO()
        sys.stdout = captured

        exec_start = time.perf_counter_ns()
        try:
            exec(compiled)
        except Exception as e:
            sys.stdout = old_stdout
            return {
                "source": source,
                "error": str(e),
                "compile_time_ns": compile_time,
                "exec_time_ns": time.perf_counter_ns() - exec_start,
                "total_time_ns": time.perf_counter_ns() - start,
                "output": captured.getvalue(),
            }

        sys.stdout = old_stdout
        exec_time = time.perf_counter_ns() - exec_start

        return {
            "source": source,
            "error": None,
            "compile_time_ns": compile_time,
            "exec_time_ns": exec_time,
            "total_time_ns": time.perf_counter_ns() - start,
            "output": captured.getvalue(),
        }
