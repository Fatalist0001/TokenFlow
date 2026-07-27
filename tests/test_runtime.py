import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.parser.ast import *
from src.runtime.runtime import ExecutionRuntime, StreamOutput


def test_assign_and_variable():
    runtime = ExecutionRuntime()
    stmt = Assignment(target=Variable("x"), value=Constant(10))
    runtime.execute(stmt)
    assert runtime.variables["x"] == 10


def test_binary_op():
    runtime = ExecutionRuntime()
    expr = BinaryOp(left=Variable("x"), op=BinOp.ADD, right=Constant(5))
    runtime.variables["x"] = 10
    result = runtime._evaluate(expr)
    assert result == 15


def test_print_builtin():
    output = StreamOutput()
    runtime = ExecutionRuntime(output=output)
    call = Call(function=Variable("print"), arguments=[Constant("hello")])
    stmt = ExpressionStatement(expression=call)
    runtime.execute(stmt)
    assert "hello" in output.get_output()


def test_if_true():
    runtime = ExecutionRuntime()
    if_stmt = If(
        condition=Constant(True),
        body=[Assignment(target=Variable("x"), value=Constant(42))],
    )
    runtime.execute(if_stmt)
    assert runtime.variables.get("x") == 42


def test_if_false():
    runtime = ExecutionRuntime()
    if_stmt = If(
        condition=Constant(False),
        body=[Assignment(target=Variable("x"), value=Constant(42))],
    )
    runtime.execute(if_stmt)
    assert runtime.variables.get("x") is None


def test_while():
    runtime = ExecutionRuntime()
    runtime.variables["x"] = 0
    while_stmt = While(
        condition=BinaryOp(
            left=Variable("x"),
            op=BinOp.LT,
            right=Constant(3),
        ),
        body=[
            Assignment(
                target=Variable("x"),
                value=BinaryOp(
                    left=Variable("x"),
                    op=BinOp.ADD,
                    right=Constant(1),
                ),
            )
        ],
    )
    runtime.execute(while_stmt)
    assert runtime.variables["x"] == 3


def test_comparison():
    runtime = ExecutionRuntime()
    runtime.variables["x"] = 10
    result = runtime._evaluate(
        BinaryOp(left=Variable("x"), op=BinOp.GT, right=Constant(5))
    )
    assert result is True


if __name__ == "__main__":
    test_assign_and_variable()
    test_binary_op()
    test_print_builtin()
    test_if_true()
    test_if_false()
    test_while()
    test_comparison()
    print("All runtime tests passed!")
