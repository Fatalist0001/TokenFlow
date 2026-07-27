import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.lexer.incremental_lexer import IncrementalLexer, LexicalToken, TokenType
from src.parser.incremental_parser import IncrementalParser, Status
from src.parser.ast import *


def _parse_tokens(tokens):
    parser = IncrementalParser()
    last_result = None
    for tok in tokens:
        result = parser.push_token(tok)
        if result.status == Status.COMPLETE:
            last_result = result
    return last_result


def tokenize(source: str):
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(source.encode("utf-8"))
    tokens += lexer.flush()
    return tokens


def test_parse_assignment():
    tokens = tokenize("x = 10\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    assert isinstance(result.node, Assignment)
    assert result.node.target.name == "x"
    assert isinstance(result.node.value, Constant)
    assert result.node.value.value == 10


def test_parse_expression():
    tokens = tokenize("x + 10\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    assert isinstance(result.node, ExpressionStatement)
    assert isinstance(result.node.expression, BinaryOp)


def test_parse_print_call():
    tokens = tokenize('print("hello")\n')
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    assert isinstance(result.node, ExpressionStatement)
    assert isinstance(result.node.expression, Call)
    assert result.node.expression.function.name == "print"


def test_parse_if():
    tokens = tokenize("if x > 5:\n    print(x)\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    assert isinstance(result.node, If)
    assert len(result.node.body) == 1


def test_parse_while():
    tokens = tokenize("while x < 3:\n    x = x + 1\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    assert isinstance(result.node, While)
    assert len(result.node.body) >= 1


def test_incomplete_input():
    tokens = tokenize("x = ")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.INCOMPLETE


def test_parse_binary_op():
    tokens = tokenize("x + y * 2\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE
    expr = result.node.expression
    assert isinstance(expr, BinaryOp)
    assert expr.op == BinOp.ADD


def test_parse_comparison():
    tokens = tokenize("x >= 10\n")
    parser = IncrementalParser()
    for tok in tokens:
        result = parser.push_token(tok)
    assert result.status == Status.COMPLETE


if __name__ == "__main__":
    test_parse_assignment()
    test_parse_expression()
    test_parse_print_call()
    test_parse_if()
    test_parse_while()
    test_incomplete_input()
    test_parse_binary_op()
    test_parse_comparison()
    print("All parser tests passed!")
