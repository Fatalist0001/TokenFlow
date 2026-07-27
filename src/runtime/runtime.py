from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Union

from src.parser.ast import (
    Assignment, BinaryOp, BinOp, Call, Constant,
    Expression, ExpressionStatement, If, Node,
    Statement, UnaryOp, UnaryOp as UnaryOpType,
    Variable, While,
)
from src.runtime.builtins import BUILTINS


class RuntimeEventType(Enum):
    ASSIGN = auto()
    CALL = auto()
    BINOP = auto()
    UNARYOP = auto()
    VARIABLE_GET = auto()
    CONSTANT = auto()
    IF_CONDITION = auto()
    IF_BRANCH = auto()
    WHILE_ITERATION = auto()
    OUTPUT = auto()
    ERROR = auto()


@dataclass
class RuntimeEvent:
    event_type: RuntimeEventType
    detail: str = ""
    value: Any = None


class StreamOutput:
    def __init__(self):
        self.lines: List[str] = []

    def write(self, text: str):
        self.lines.append(text)

    def get_output(self) -> str:
        return "".join(self.lines)

    def clear(self):
        self.lines.clear()


class ExecutionRuntime:
    def __init__(self, output: Optional[StreamOutput] = None):
        self.variables: Dict[str, Any] = {}
        self.output = output or StreamOutput()
        self._builtins: Dict[str, Callable] = {}
        self._events: List[RuntimeEvent] = []
        self._event_callback = None
        self._max_while_iterations: int = 1000

        self._register_builtin("print", self._make_print())
        for name, func in BUILTINS.items():
            if name != "print":
                self._register_builtin(name, func)

    def _register_builtin(self, name: str, func: Callable):
        self._builtins[name] = func

    def _make_print(self):
        output = self.output
        def _print(*args, **kwargs):
            import sys
            text = " ".join(str(a) for a in args)
            output.write(text + "\n")
            print(text, file=sys.stdout)
            sys.stdout.flush()
        return _print

    def set_event_callback(self, callback):
        self._event_callback = callback

    def _emit(self, event: RuntimeEvent):
        self._events.append(event)
        if self._event_callback:
            self._event_callback(event)

    def get_events(self) -> List[RuntimeEvent]:
        return list(self._events)

    def execute(self, node: Node):
        if isinstance(node, list):
            for child in node:
                self.execute(child)
        elif isinstance(node, Statement):
            self._execute_statement(node)
        elif isinstance(node, Expression):
            return self._evaluate(node)
        return None

    def _execute_statement(self, stmt: Statement):
        if isinstance(stmt, Assignment):
            value = self._evaluate(stmt.value)
            self.variables[stmt.target.name] = value
            self._emit(RuntimeEvent(RuntimeEventType.ASSIGN, f"{stmt.target.name} = {value}", value))

        elif isinstance(stmt, ExpressionStatement):
            self._evaluate(stmt.expression)

        elif isinstance(stmt, If):
            cond = self._evaluate(stmt.condition)
            self._emit(RuntimeEvent(RuntimeEventType.IF_CONDITION, str(cond), cond))
            if cond:
                self._emit(RuntimeEvent(RuntimeEventType.IF_BRANCH, "true"))
                for body_stmt in stmt.body:
                    self._execute_statement(body_stmt)
            elif stmt.else_body:
                self._emit(RuntimeEvent(RuntimeEventType.IF_BRANCH, "false"))
                for body_stmt in stmt.else_body:
                    self._execute_statement(body_stmt)

        elif isinstance(stmt, While):
            iterations = 0
            while self._evaluate(stmt.condition):
                self._emit(RuntimeEvent(RuntimeEventType.WHILE_ITERATION, str(iterations)))
                for body_stmt in stmt.body:
                    self._execute_statement(body_stmt)
                iterations += 1
                if iterations >= self._max_while_iterations:
                    break

        else:
            raise RuntimeError(f"Unknown statement type: {type(stmt).__name__}")

    def _evaluate(self, expr: Expression) -> Any:
        if isinstance(expr, Constant):
            self._emit(RuntimeEvent(RuntimeEventType.CONSTANT, str(expr.value), expr.value))
            return expr.value

        if isinstance(expr, Variable):
            name = expr.name
            if name in self.variables:
                value = self.variables[name]
                self._emit(RuntimeEvent(RuntimeEventType.VARIABLE_GET, name, value))
                return value
            if name in self._builtins:
                return self._builtins[name]
            raise RuntimeError(f"NameError: '{name}' is not defined")

        if isinstance(expr, BinaryOp):
            left = self._evaluate(expr.left)
            right = self._evaluate(expr.right)
            value = self._apply_binop(left, expr.op, right)
            self._emit(RuntimeEvent(RuntimeEventType.BINOP, str(value), value))
            return value

        if isinstance(expr, UnaryOp):
            operand = self._evaluate(expr.operand)
            value = self._apply_unaryop(expr.op, operand)
            self._emit(RuntimeEvent(RuntimeEventType.UNARYOP, str(value), value))
            return value

        if isinstance(expr, Call):
            func = self._evaluate(expr.function)
            args = [self._evaluate(arg) for arg in expr.arguments]
            if callable(func):
                result = func(*args)
                self._emit(RuntimeEvent(RuntimeEventType.CALL, f"{expr.function}(...)", result))
                return result
            raise RuntimeError(f"'{expr.function}' is not callable")

        raise RuntimeError(f"Unknown expression type: {type(expr).__name__}")

    def _apply_binop(self, left: Any, op: BinOp, right: Any) -> Any:
        if op == BinOp.ADD:
            return left + right
        elif op == BinOp.SUB:
            return left - right
        elif op == BinOp.MUL:
            return left * right
        elif op == BinOp.DIV:
            return left / right
        elif op == BinOp.FLOOR_DIV:
            return left // right
        elif op == BinOp.MOD:
            return left % right
        elif op == BinOp.POW:
            return left ** right
        elif op == BinOp.EQ:
            return left == right
        elif op == BinOp.NE:
            return left != right
        elif op == BinOp.LT:
            return left < right
        elif op == BinOp.GT:
            return left > right
        elif op == BinOp.LE:
            return left <= right
        elif op == BinOp.GE:
            return left >= right
        elif op == BinOp.AND:
            return left and right
        elif op == BinOp.OR:
            return left or right
        raise RuntimeError(f"Unknown binary operator: {op}")

    def _apply_unaryop(self, op: UnaryOpType, operand: Any) -> Any:
        if op == UnaryOpType.NEG:
            return -operand
        elif op == UnaryOpType.POS:
            return +operand
        elif op == UnaryOpType.NOT:
            return not operand
        raise RuntimeError(f"Unknown unary operator: {op}")
