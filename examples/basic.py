import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.lexer.incremental_lexer import IncrementalLexer, TokenType
from src.parser.incremental_parser import IncrementalParser, Status
from src.runtime.runtime import ExecutionRuntime

print("=== Basic Pipeline Demo ===")

lexer = IncrementalLexer()
parser = IncrementalParser()
runtime = ExecutionRuntime()

source = "x = 10\nprint(x)\ny = x + 20\nprint(y)\n"
print(f"Source: {source!r}\n")

data = source.encode("utf-8")
for i in range(0, len(data), 2):
    chunk = data[i:i + 2]
    tokens = lexer.push_fragment(chunk)
    for token in tokens:
        print(f"  [LEX] {token.type.name:12} {token.value}")
        result = parser.push_token(token)
        if result.status == Status.COMPLETE and result.node:
            print(f"  [PARSER] Statement completed: {type(result.node).__name__}")
            runtime.execute(result.node)
            print(f"  [RUNTIME] vars: {dict(runtime.variables)}")
            if runtime.output.get_output():
                print(f"  [OUTPUT] {runtime.output.get_output()}")
        elif result.status == Status.ERROR:
            print(f"  [ERROR] {result.message}")

tokens = lexer.flush()
for token in tokens:
    print(f"  [LEX] {token.type.name:12} {token.value}")
    result = parser.push_token(token)
    if result.status == Status.COMPLETE and result.node:
        print(f"  [PARSER] Statement completed: {type(result.node).__name__}")
        runtime.execute(result.node)

result = parser.flush()
if result.status == Status.COMPLETE and result.node:
    print(f"  [PARSER] Final statement: {type(result.node).__name__}")
    runtime.execute(result.node)

print(f"\nFinal variables: {runtime.variables}")
print(f"Output: {runtime.output.get_output()}")
