import time
from typing import Callable, Dict, List, Optional, Tuple

from src.backends.custom_backend import CustomBackend, PipelineEventType
from src.backends.python_backend import PythonBackend
from src.lexer.fragments import TokenFragmentResolver, VocabularyResolver
from src.runtime.runtime import ExecutionRuntime
from src.token_stream.stream import TokenEvent


class StreamingBenchmark:
    def __init__(self, mode: str = "custom", resolver: Optional[TokenFragmentResolver] = None):
        self._resolver = resolver or VocabularyResolver()
        self._mode = mode
        self._events: List[dict] = []

        if mode == "custom":
            self._backend = CustomBackend()
        elif mode == "python":
            self._backend = PythonBackend()
        else:
            raise ValueError(f"Unknown mode: {mode}")

    def run(self, token_ids: List[int]) -> dict:
        fragment_times: List[float] = []
        token_times: List[float] = []
        statement_times: List[dict] = []
        output_times: List[float] = []

        time_to_first_token = 0.0
        time_to_first_statement = 0.0
        time_to_first_output = 0.0

        start = time.perf_counter_ns()
        first_token = True
        first_statement = True

        def on_event(event):
            nonlocal first_token, first_statement

        token_start = time.perf_counter_ns()
        for i, tid in enumerate(token_ids):
            fragment = self._resolver.resolve(tid)
            now = time.perf_counter_ns()
            token_times.append(now)

            if first_token:
                time_to_first_token = now - start
                first_token = False

            if fragment:
                err = self._backend.push_fragment(fragment.data)
                if err:
                    return {
                        "error": err,
                        "tokens_processed": i + 1,
                        "total_time_ns": time.perf_counter_ns() - start,
                    }

        err = self._backend.flush()
        if err:
            return {"error": err}

        end = time.perf_counter_ns()

        output = self._backend.get_output()

        if hasattr(self._backend, "get_events"):
            pipeline_events = self._backend.get_events()
            for ev in pipeline_events:
                if ev.event_type == PipelineEventType.TOKEN_RECEIVED and time_to_first_token == 0:
                    time_to_first_token = ev.timestamp - start
                if ev.event_type == PipelineEventType.STATEMENT_COMPLETED and first_statement:
                    time_to_first_statement = ev.timestamp - start
                    first_statement = False

        return {
            "error": None,
            "output": output,
            "total_time_ns": end - start,
            "time_to_first_token_ns": time_to_first_token,
            "time_to_first_statement_ns": time_to_first_statement,
            "tokens_processed": len(token_ids),
        }


def compare_modes(token_ids: List[int], resolver: TokenFragmentResolver) -> Dict[str, dict]:
    results = {}

    bm_custom = StreamingBenchmark(mode="custom", resolver=resolver)
    results["custom"] = bm_custom.run(token_ids)

    bm_python = StreamingBenchmark(mode="python", resolver=resolver)
    results["python"] = bm_python.run(token_ids)

    return results
