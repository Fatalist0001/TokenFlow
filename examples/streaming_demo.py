import sys
import os
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.backends.custom_backend import CustomBackend, PipelineEvent, PipelineEventType
from src.backends.python_backend import PythonBackend
from src.benchmarks.baseline import BaselineRunner
from src.lexer.fragments import VocabularyResolver

TEST_PROGRAMS = {
    "test1": [b"x = 10\n", b'print(x)\n'],
    "test2": [b"x = 10\n", b"y = 20\n", b"print(x + y)\n"],
    "test3": [b"x = 10\n", b"if x > 5:\n", b"    print(42)\n"],
    "test4": [b"x = 0\n", b"while x < 3:\n", b"    print(x)\n", b"    x = x + 1\n"],
    "test5": [b'print("hello world")\n'],
}


def run_demo_custom(program_name: str, fragments: list):
    print(f"\n{'='*60}")
    print(f"Demo: {program_name} (Custom Backend)")
    print(f"{'='*60}")

    backend = CustomBackend()

    def on_event(event: PipelineEvent):
        if event.event_type == PipelineEventType.TOKEN_RECEIVED:
            print(f"  [TOKEN] {event.detail!r}")
        elif event.event_type == PipelineEventType.LEXER_TOKEN:
            print(f"  [LEX]   {event.detail}")
        elif event.event_type == PipelineEventType.STATEMENT_COMPLETED:
            print(f"  [PARSE] Statement completed")
        elif event.event_type == PipelineEventType.EXECUTION_STARTED:
            print(f"  [EXEC]  Executing...")
        elif event.event_type == PipelineEventType.EXECUTION_FINISHED:
            if event.data and hasattr(event.data, 'event_type'):
                if event.data.event_type.name == 'CALL':
                    pass
            print(f"  [DONE]")
        elif event.event_type == PipelineEventType.OUTPUT:
            print(f"  [OUT]   {event.detail}")
        elif event.event_type == PipelineEventType.ERROR:
            print(f"  [ERR]   {event.detail}")

    backend.set_event_callback(on_event)

    for fragment in fragments:
        time.sleep(0.05)
        err = backend.push_fragment(fragment)
        if err:
            print(f"Error: {err}")
            break

    backend.flush()

    output = backend.get_output()
    if output:
        print(f"\nFinal output: {output}")
    print(f"Variables: {dict(backend.runtime.variables)}")


def run_compare():
    from src.lexer.fragments import VocabularyResolver
    from src.benchmarks.streaming import StreamingBenchmark

    print(f"\n{'='*60}")
    print("Comparison: Baseline vs Streaming (Custom) vs Streaming (Python)")
    print(f"{'='*60}")

    resolver = VocabularyResolver()
    all_data = b"".join(TEST_PROGRAMS["test2"])
    token_ids = list(range(len(all_data)))
    for i, b in enumerate(all_data):
        resolver.add_token(i, bytes([b]))

    baseline = BaselineRunner(vocab_resolver=resolver)
    b_result = baseline.run(token_ids)
    print(f"\nBaseline:")
    print(f"  Output: {b_result['output']!r}")
    print(f"  Total: {b_result['total_time_ns']/1e6:.3f} ms")

    bm_custom = StreamingBenchmark(mode="custom", resolver=resolver)
    s_result = bm_custom.run(token_ids)
    print(f"\nStreaming (Custom):")
    print(f"  Output: {s_result['output']!r}")
    print(f"  Total: {s_result['total_time_ns']/1e6:.3f} ms")

    bm_python = StreamingBenchmark(mode="python", resolver=resolver)
    p_result = bm_python.run(token_ids)
    print(f"\nStreaming (Python):")
    print(f"  Output: {p_result['output']!r}")
    print(f"  Total: {p_result['total_time_ns']/1e6:.3f} ms")


if __name__ == "__main__":
    if "--compare" in sys.argv:
        run_compare()
    else:
        for name, fragments in TEST_PROGRAMS.items():
            run_demo_custom(name, fragments)
