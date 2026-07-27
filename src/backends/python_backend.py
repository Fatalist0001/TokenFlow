import ast as py_ast
import builtins
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.parser.ast import (
    Assignment, BinaryOp, BinOp, Call, Constant,
    ExpressionStatement, If, Node, Statement,
    UnaryOp, UnaryOp as UnaryOpType, Variable, While,
)
from src.parser.incremental_parser import IncrementalParser, ParseResult, Status
from src.lexer.incremental_lexer import IncrementalLexer, LexicalToken


class PythonBackend:
    def __init__(self):
        self.lexer = IncrementalLexer()
        self.parser = IncrementalParser()
        self._global_ns: Dict[str, Any] = {}
        self._output: List[str] = []

        import sys as _sys
        def _capture_print(*args, **kwargs):
            import sys
            text = " ".join(str(a) for a in args)
            self._output.append(text)
            print(text, file=_sys.stdout, **kwargs)
            _sys.stdout.flush()

        self._global_ns["print"] = _capture_print
        for name in ("len", "range", "int", "float", "str", "type"):
            self._global_ns[name] = getattr(builtins, name)

    def get_output(self) -> str:
        return "\n".join(self._output)

    def push_fragment(self, fragment: bytes) -> Optional[str]:
        lexical_tokens = self.lexer.push_fragment(fragment)
        error = None
        for lt in lexical_tokens:
            result = self.parser.push_token(lt)
            if result.status == Status.COMPLETE and result.node:
                error = self._execute_node(result.node)
                if error:
                    return error
            elif result.status == Status.ERROR:
                return result.message
        return error

    def flush(self) -> Optional[str]:
        tokens = self.lexer.flush()
        for lt in tokens:
            result = self.parser.push_token(lt)
            if result.status == Status.COMPLETE and result.node:
                err = self._execute_node(result.node)
                if err:
                    return err
        result = self.parser.flush()
        if result.status == Status.COMPLETE and result.node:
            err = self._execute_node(result.node)
            if err:
                return err
        return None

    def _execute_node(self, node: Node) -> Optional[str]:
        try:
            py_node = self._to_python_ast(node)
            py_ast.fix_missing_locations(py_node)
            if not isinstance(py_node, py_ast.Module):
                py_node = py_ast.Module(body=[py_node], type_ignores=[])
            code = compile(py_node, "<stream>", "exec", flags=0, dont_inherit=True)
            exec(code, self._global_ns)
            return None
        except SyntaxError as e:
            return f"SyntaxError: {e}"
        except Exception as e:
            return f"RuntimeError: {type(e).__name__}: {e}"

    def _to_python_ast(self, node: Node) -> py_ast.AST:
        if isinstance(node, Constant):
            return py_ast.Constant(value=node.value)

        if isinstance(node, Variable):
            return py_ast.Name(id=node.name, ctx=py_ast.Load())

        if isinstance(node, BinaryOp):
            op_map = {
                BinOp.ADD: py_ast.Add(),
                BinOp.SUB: py_ast.Sub(),
                BinOp.MUL: py_ast.Mult(),
                BinOp.DIV: py_ast.Div(),
                BinOp.FLOOR_DIV: py_ast.FloorDiv(),
                BinOp.MOD: py_ast.Mod(),
                BinOp.POW: py_ast.Pow(),
                BinOp.EQ: py_ast.Eq(),
                BinOp.NE: py_ast.NotEq(),
                BinOp.LT: py_ast.Lt(),
                BinOp.GT: py_ast.Gt(),
                BinOp.LE: py_ast.LtE(),
                BinOp.GE: py_ast.GtE(),
            }
            return py_ast.BinOp(
                left=self._to_python_ast(node.left),
                op=op_map[node.op],
                right=self._to_python_ast(node.right),
            )

        if isinstance(node, UnaryOp):
            op_map = {
                UnaryOpType.POS: py_ast.UAdd(),
                UnaryOpType.NEG: py_ast.USub(),
                UnaryOpType.NOT: py_ast.Not(),
            }
            return py_ast.UnaryOp(
                op=op_map[node.op],
                operand=self._to_python_ast(node.operand),
            )

        if isinstance(node, Call):
            return py_ast.Call(
                func=self._to_python_ast(node.function),
                args=[self._to_python_ast(a) for a in node.arguments],
                keywords=[],
            )

        if isinstance(node, Assignment):
            return py_ast.Assign(
                targets=[py_ast.Name(id=node.target.name, ctx=py_ast.Store())],
                value=self._to_python_ast(node.value),
            )

        if isinstance(node, ExpressionStatement):
            return py_ast.Expr(value=self._to_python_ast(node.expression))

        if isinstance(node, If):
            body = [self._to_python_ast(s) for s in node.body]
            orelse = [self._to_python_ast(s) for s in (node.else_body or [])]
            return py_ast.If(
                test=self._to_python_ast(node.condition),
                body=body,
                orelse=orelse,
            )

        if isinstance(node, While):
            return py_ast.While(
                test=self._to_python_ast(node.condition),
                body=[self._to_python_ast(s) for s in node.body],
                orelse=[],
            )

        raise RuntimeError(f"Cannot convert {type(node).__name__} to Python AST")
