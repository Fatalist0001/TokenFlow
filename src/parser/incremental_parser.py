from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, List, Optional, Tuple, Union

from src.lexer.incremental_lexer import LexicalToken, TokenType
from src.parser.ast import (
    Assignment, BinaryOp, BinOp, Call, Constant,
    Expression, ExpressionStatement, If, Node,
    Statement, UnaryOp as UnaryOpNode, UnaryOp as UnaryOpType,
    Variable, While,
)


class Status(Enum):
    COMPLETE = auto()
    INCOMPLETE = auto()
    ERROR = auto()


@dataclass
class ParseResult:
    status: Status
    node: Optional[Node] = None
    consumed: int = 0
    message: str = ""


class BlockContext:
    def __init__(self, block_type: str, condition: Expression):
        self.type = block_type
        self.condition = condition
        self.body: List[Statement] = []
        self.phase = "body"


class IncrementalParser:
    def __init__(self):
        self._buffer: List[LexicalToken] = []
        self._pos: int = 0
        self._blocks: List[BlockContext] = []
        self._error_recovery: bool = False

    def push_token(self, token: LexicalToken) -> ParseResult:
        self._buffer.append(token)
        return self._process()

    def flush(self) -> ParseResult:
        if self._blocks:
            block = self._blocks.pop()
            node = self._make_block_node(block)
            return ParseResult(Status.COMPLETE, node, consumed=0)
        return ParseResult(Status.INCOMPLETE)

    def _process(self) -> ParseResult:
        results: List[Statement] = []

        while self._pos < len(self._buffer):
            tok = self._buffer[self._pos]

            if self._blocks:
                block = self._blocks[-1]
                if block.phase == "body":
                    if tok.type == TokenType.DEDENT:
                        self._pos += 1
                        completed = self._blocks.pop()
                        node = self._make_block_node(completed)
                        results.append(node)
                        continue
                    elif tok.type == TokenType.INDENT:
                        self._pos += 1
                        continue
                    else:
                        stmt_result = self._parse_statement(self._pos)
                        if stmt_result.status == Status.COMPLETE:
                            if stmt_result.node is not None:
                                block.body.append(stmt_result.node)
                            self._pos += stmt_result.consumed
                        elif stmt_result.status == Status.ERROR:
                            return stmt_result
                        else:
                            break
                else:
                    break
            else:
                tok = self._buffer[self._pos]
                if tok.type == TokenType.KEYWORD_IF:
                    result = self._parse_if()
                    if result.status == Status.COMPLETE:
                        results.append(result.node)
                    elif result.status == Status.ERROR:
                        return result
                    else:
                        break
                elif tok.type == TokenType.KEYWORD_WHILE:
                    result = self._parse_while()
                    if result.status == Status.COMPLETE:
                        results.append(result.node)
                    elif result.status == Status.ERROR:
                        return result
                    else:
                        break
                else:
                    stmt_result = self._parse_statement(self._pos)
                    if stmt_result.status == Status.COMPLETE:
                        if stmt_result.node is not None:
                            results.append(stmt_result.node)
                        self._pos += stmt_result.consumed
                    elif stmt_result.status == Status.ERROR:
                        return stmt_result
                    else:
                        break

        if results:
            self._buffer = self._buffer[self._pos:]
            self._pos = 0
            if len(results) == 1:
                return ParseResult(Status.COMPLETE, results[0])
            return ParseResult(Status.COMPLETE, results)

        if self._error_recovery:
            self._error_recovery = False
            self._buffer = []
            self._pos = 0
            return ParseResult(Status.COMPLETE, None)

        return ParseResult(Status.INCOMPLETE)

    def _make_block_node(self, block: BlockContext) -> Statement:
        if block.type == "if":
            return If(condition=block.condition, body=block.body)
        elif block.type == "while":
            return While(condition=block.condition, body=block.body)
        return ExpressionStatement(block.condition)

    def _parse_if(self) -> ParseResult:
        pos = self._pos
        if pos >= len(self._buffer) or self._buffer[pos].type != TokenType.KEYWORD_IF:
            return ParseResult(Status.ERROR, message="Expected IF")

        pos += 1
        cond_result = self._parse_expression(pos)
        if cond_result.status == Status.INCOMPLETE:
            return ParseResult(Status.INCOMPLETE)
        if cond_result.status == Status.ERROR:
            return cond_result

        pos += cond_result.consumed
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type != TokenType.COLON:
            return ParseResult(Status.ERROR, message="Expected ':' after if condition")

        pos += 1
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type == TokenType.NEWLINE:
            pos += 1
        elif self._buffer[pos].type == TokenType.COLON:
            return ParseResult(Status.ERROR, message="Empty if body")

        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type == TokenType.INDENT:
            pos += 1

        block = BlockContext("if", cond_result.node)
        self._blocks.append(block)
        self._pos = pos
        return ParseResult(Status.INCOMPLETE)

    def _parse_while(self) -> ParseResult:
        pos = self._pos
        if pos >= len(self._buffer) or self._buffer[pos].type != TokenType.KEYWORD_WHILE:
            return ParseResult(Status.ERROR, message="Expected WHILE")

        pos += 1
        cond_result = self._parse_expression(pos)
        if cond_result.status == Status.INCOMPLETE:
            return ParseResult(Status.INCOMPLETE)
        if cond_result.status == Status.ERROR:
            return cond_result

        pos += cond_result.consumed
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type != TokenType.COLON:
            return ParseResult(Status.ERROR, message="Expected ':' after while condition")

        pos += 1
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type == TokenType.NEWLINE:
            pos += 1

        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type == TokenType.INDENT:
            pos += 1

        block = BlockContext("while", cond_result.node)
        self._blocks.append(block)
        self._pos = pos
        return ParseResult(Status.INCOMPLETE)

    def _parse_statement(self, pos: int) -> ParseResult:
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        tok = self._buffer[pos]

        if tok.type == TokenType.DEDENT:
            return ParseResult(Status.COMPLETE, consumed=1)

        if tok.type == TokenType.NEWLINE:
            return ParseResult(Status.COMPLETE, consumed=1)

        if tok.type in (TokenType.KEYWORD_IF, TokenType.KEYWORD_WHILE):
            return ParseResult(Status.INCOMPLETE)

        assign_result = self._try_parse_assignment(pos)
        if assign_result.status == Status.COMPLETE:
            return assign_result
        if assign_result.status == Status.ERROR:
            pass

        expr_result = self._try_parse_expression_statement(pos)
        if expr_result.status != Status.INCOMPLETE:
            return expr_result

        return ParseResult(Status.INCOMPLETE)

    def _try_parse_assignment(self, pos: int) -> ParseResult:
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos].type != TokenType.IDENTIFIER:
            return ParseResult(Status.INCOMPLETE)

        if pos + 1 >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos + 1].type != TokenType.EQ:
            return ParseResult(Status.INCOMPLETE)

        var_name = self._buffer[pos].value
        expr_pos = pos + 2

        expr_result = self._parse_expression(expr_pos)
        if expr_result.status == Status.INCOMPLETE:
            return ParseResult(Status.INCOMPLETE)
        if expr_result.status == Status.ERROR:
            return expr_result

        total = expr_pos + expr_result.consumed - pos
        if pos + total >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[pos + total].type != TokenType.NEWLINE:
            return ParseResult(Status.ERROR, message="Expected NEWLINE after assignment")

        node = Assignment(target=Variable(var_name), value=expr_result.node)
        return ParseResult(Status.COMPLETE, node, consumed=total + 1)

    def _try_parse_expression_statement(self, pos: int) -> ParseResult:
        expr_result = self._parse_expression(pos)
        if expr_result.status != Status.COMPLETE:
            return expr_result

        total = pos + expr_result.consumed
        if total >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        if self._buffer[total].type == TokenType.NEWLINE:
            node = ExpressionStatement(expression=expr_result.node)
            return ParseResult(Status.COMPLETE, node, consumed=expr_result.consumed + 1)

        if self._buffer[total].type in (TokenType.DEDENT, TokenType.INDENT):
            node = ExpressionStatement(expression=expr_result.node)
            return ParseResult(Status.COMPLETE, node, consumed=expr_result.consumed)

        return ParseResult(Status.INCOMPLETE)

    def _parse_expression(self, pos: int) -> ParseResult:
        return self._parse_binary_op(pos, 0)

    def _parse_binary_op(self, pos: int, min_prec: int) -> ParseResult:
        result = self._parse_unary(pos)
        if result.status != Status.COMPLETE:
            return result

        left = result.node
        consumed = result.consumed
        pos += consumed

        while pos < len(self._buffer):
            tok = self._buffer[pos]
            binop = self._token_to_binop(tok.type)
            if binop is None:
                break

            prec = self._precedence(binop)
            if prec < min_prec:
                break

            next_min = prec if binop in (BinOp.POW,) else prec + 1
            pos += 1

            right_result = self._parse_binary_op(pos, next_min)
            if right_result.status != Status.COMPLETE:
                return right_result

            left = BinaryOp(left=left, op=binop, right=right_result.node)
            consumed += 1 + right_result.consumed
            pos += right_result.consumed

        return ParseResult(Status.COMPLETE, left, consumed=consumed)

    def _parse_unary(self, pos: int) -> ParseResult:
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        tok = self._buffer[pos]
        if tok.type == TokenType.MINUS:
            result = self._parse_unary(pos + 1)
            if result.status != Status.COMPLETE:
                return result
            return ParseResult(
                Status.COMPLETE,
                UnaryOpNode(op=UnaryOpType.NEG, operand=result.node),
                consumed=1 + result.consumed,
            )
        if tok.type == TokenType.PLUS:
            result = self._parse_unary(pos + 1)
            if result.status != Status.COMPLETE:
                return result
            return ParseResult(
                Status.COMPLETE,
                UnaryOpNode(op=UnaryOpType.POS, operand=result.node),
                consumed=1 + result.consumed,
            )
        if tok.type == TokenType.KEYWORD_NOT:
            result = self._parse_unary(pos + 1)
            if result.status != Status.COMPLETE:
                return result
            return ParseResult(
                Status.COMPLETE,
                UnaryOpNode(op=UnaryOpType.NOT, operand=result.node),
                consumed=1 + result.consumed,
            )

        return self._parse_atom(pos)

    def _parse_atom(self, pos: int) -> ParseResult:
        if pos >= len(self._buffer):
            return ParseResult(Status.INCOMPLETE)

        tok = self._buffer[pos]

        if tok.type == TokenType.NUMBER:
            raw = tok.value
            if "." in raw:
                try:
                    value = float(raw)
                except ValueError:
                    return ParseResult(Status.ERROR, message=f"Invalid float: {raw}")
            else:
                try:
                    value = int(raw)
                except ValueError:
                    return ParseResult(Status.ERROR, message=f"Invalid int: {raw}")
            return ParseResult(Status.COMPLETE, Constant(value), consumed=1)

        if tok.type == TokenType.STRING:
            raw = tok.value
            if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in '"\'':
                content = raw[1:-1]
                value = self._unescape_string(content)
                return ParseResult(Status.COMPLETE, Constant(value), consumed=1)
            return ParseResult(Status.ERROR, message=f"Malformed string: {raw}")

        if tok.type == TokenType.KEYWORD_TRUE:
            return ParseResult(Status.COMPLETE, Constant(True), consumed=1)
        if tok.type == TokenType.KEYWORD_FALSE:
            return ParseResult(Status.COMPLETE, Constant(False), consumed=1)
        if tok.type == TokenType.KEYWORD_NONE:
            return ParseResult(Status.COMPLETE, Constant(None), consumed=1)

        if tok.type == TokenType.IDENTIFIER:
            name = tok.value
            start_pos = pos

            if pos + 1 < len(self._buffer) and self._buffer[pos + 1].type == TokenType.LPAREN:
                pos += 2
                args: List[Expression] = []

                if pos < len(self._buffer) and self._buffer[pos].type != TokenType.RPAREN:
                    while True:
                        arg_result = self._parse_expression(pos)
                        if arg_result.status == Status.INCOMPLETE:
                            return ParseResult(Status.INCOMPLETE)
                        if arg_result.status == Status.ERROR:
                            return arg_result
                        args.append(arg_result.node)
                        pos += arg_result.consumed

                        if pos < len(self._buffer) and self._buffer[pos].type == TokenType.COMMA:
                            pos += 1
                        else:
                            break

                if pos >= len(self._buffer) or self._buffer[pos].type != TokenType.RPAREN:
                    return ParseResult(Status.INCOMPLETE)

                consumed = pos + 1 - start_pos

                return ParseResult(
                    Status.COMPLETE,
                    Call(function=Variable(name), arguments=args),
                    consumed=consumed,
                )

            return ParseResult(Status.COMPLETE, Variable(name), consumed=1)

        if tok.type == TokenType.LPAREN:
            pos += 1
            expr_result = self._parse_expression(pos)
            if expr_result.status != Status.COMPLETE:
                return expr_result

            pos += expr_result.consumed
            if pos >= len(self._buffer) or self._buffer[pos].type != TokenType.RPAREN:
                return ParseResult(Status.INCOMPLETE)

            return ParseResult(
                Status.COMPLETE,
                expr_result.node,
                consumed=1 + expr_result.consumed + 1,
            )

        return ParseResult(Status.INCOMPLETE)

    def _token_to_binop(self, ttype: TokenType) -> Optional[BinOp]:
        mapping = {
            TokenType.PLUS: BinOp.ADD,
            TokenType.MINUS: BinOp.SUB,
            TokenType.STAR: BinOp.MUL,
            TokenType.SLASH: BinOp.DIV,
            TokenType.DOUBLESLASH: BinOp.FLOOR_DIV,
            TokenType.PERCENT: BinOp.MOD,
            TokenType.DOUBLESTAR: BinOp.POW,
            TokenType.EQEQ: BinOp.EQ,
            TokenType.NE: BinOp.NE,
            TokenType.LT: BinOp.LT,
            TokenType.GT: BinOp.GT,
            TokenType.LE: BinOp.LE,
            TokenType.GE: BinOp.GE,
            TokenType.KEYWORD_AND: BinOp.AND,
            TokenType.KEYWORD_OR: BinOp.OR,
        }
        return mapping.get(ttype)

    def _precedence(self, op: BinOp) -> int:
        pre = {
            BinOp.OR: 1,
            BinOp.AND: 2,
            BinOp.EQ: 3,
            BinOp.NE: 3,
            BinOp.LT: 3,
            BinOp.GT: 3,
            BinOp.LE: 3,
            BinOp.GE: 3,
            BinOp.ADD: 4,
            BinOp.SUB: 4,
            BinOp.MUL: 5,
            BinOp.DIV: 5,
            BinOp.FLOOR_DIV: 5,
            BinOp.MOD: 5,
            BinOp.POW: 6,
        }
        return pre.get(op, 0)

    def _unescape_string(self, s: str) -> str:
        result = []
        i = 0
        while i < len(s):
            if s[i] == "\\" and i + 1 < len(s):
                n = s[i + 1]
                escapes = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", '"': '"', "'": "'"}
                result.append(escapes.get(n, n))
                i += 2
            else:
                result.append(s[i])
                i += 1
        return "".join(result)

    def _parse_expression_until(self, pos: int, stop_types: set) -> Tuple[Optional[Expression], int]:
        expr_result = self._parse_expression(pos)
        if expr_result.status != Status.COMPLETE:
            return None, 0
        return expr_result.node, expr_result.consumed
