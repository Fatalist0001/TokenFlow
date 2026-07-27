from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, List, Optional


class BinOp(Enum):
    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    FLOOR_DIV = "//"
    MOD = "%"
    POW = "**"
    EQ = "=="
    NE = "!="
    LT = "<"
    GT = ">"
    LE = "<="
    GE = ">="
    AND = "and"
    OR = "or"


class UnaryOp(Enum):
    POS = "+"
    NEG = "-"
    NOT = "not"


class Node:
    pass


class Statement(Node):
    pass


class Expression(Node):
    pass


@dataclass
class Constant(Expression):
    value: Any


@dataclass
class Variable(Expression):
    name: str


@dataclass
class BinaryOp(Expression):
    left: Expression
    op: BinOp
    right: Expression


@dataclass
class UnaryOp(Expression):
    op: UnaryOp
    operand: Expression


@dataclass
class Call(Expression):
    function: Expression
    arguments: List[Expression] = field(default_factory=list)


@dataclass
class Assignment(Statement):
    target: Variable
    value: Expression


@dataclass
class ExpressionStatement(Statement):
    expression: Expression


@dataclass
class If(Statement):
    condition: Expression
    body: List[Statement] = field(default_factory=list)
    else_body: Optional[List[Statement]] = None


@dataclass
class While(Statement):
    condition: Expression
    body: List[Statement] = field(default_factory=list)
