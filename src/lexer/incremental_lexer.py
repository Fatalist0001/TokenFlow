from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional, Tuple


class TokenType(Enum):
    IDENTIFIER = auto()
    NUMBER = auto()
    STRING = auto()
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    DOUBLESLASH = auto()
    PERCENT = auto()
    DOUBLESTAR = auto()
    EQ = auto()
    EQEQ = auto()
    NE = auto()
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()
    LPAREN = auto()
    RPAREN = auto()
    COLON = auto()
    COMMA = auto()
    NEWLINE = auto()
    INDENT = auto()
    DEDENT = auto()
    DOT = auto()
    KEYWORD_AND = auto()
    KEYWORD_OR = auto()
    KEYWORD_NOT = auto()
    KEYWORD_IF = auto()
    KEYWORD_ELSE = auto()
    KEYWORD_WHILE = auto()
    KEYWORD_FOR = auto()
    KEYWORD_IN = auto()
    KEYWORD_TRUE = auto()
    KEYWORD_FALSE = auto()
    KEYWORD_NONE = auto()
    COMMENT = auto()


_KEYWORD_MAP = {
    "and": TokenType.KEYWORD_AND,
    "or": TokenType.KEYWORD_OR,
    "not": TokenType.KEYWORD_NOT,
    "if": TokenType.KEYWORD_IF,
    "else": TokenType.KEYWORD_ELSE,
    "while": TokenType.KEYWORD_WHILE,
    "for": TokenType.KEYWORD_FOR,
    "in": TokenType.KEYWORD_IN,
    "True": TokenType.KEYWORD_TRUE,
    "False": TokenType.KEYWORD_FALSE,
    "None": TokenType.KEYWORD_NONE,
}


@dataclass(frozen=True)
class LexicalToken:
    type: TokenType
    value: str = ""
    position: int = -1


@dataclass
class LexerEvent:
    token: LexicalToken
    fragment_bytes: int


class IncrementalLexer:
    def __init__(self):
        self._buffer: List[str] = []
        self._saved: List[str] = []
        self._indent_stack: List[int] = [0]
        self._pending_newline: bool = False
        self._token_count: int = 0

    def push_fragment(self, fragment: bytes) -> List[LexicalToken]:
        text = fragment.decode("utf-8", errors="replace")
        chars = self._saved + list(text)
        self._saved = []
        self._buffer.extend(chars)
        return self._process()

    def flush(self) -> List[LexicalToken]:
        tokens = []
        if self._saved:
            saved_text = "".join(self._saved)
            self._saved = []
            self._buffer = list(saved_text) + self._buffer
            consumed = self._flush_partial(tokens)
            if consumed:
                self._buffer = self._buffer[consumed:]
        if self._pending_newline:
            tokens.append(LexicalToken(TokenType.NEWLINE, "\n", self._token_count))
            self._token_count += 1
            self._pending_newline = False
        while len(self._indent_stack) > 1:
            self._indent_stack.pop()
            tokens.append(LexicalToken(TokenType.DEDENT, "", self._token_count))
            self._token_count += 1
        return tokens

    def _flush_partial(self, tokens: List[LexicalToken]) -> int:
        if not self._buffer:
            return 0
        text = "".join(self._buffer)
        try:
            if text[0].isalpha() or text[0] == "_":
                return len(self._buffer)
            if text[0].isdigit():
                return len(self._buffer)
            if text[0] in '"\'':
                return len(self._buffer)
        except IndexError:
            pass
        return 0

    def _process(self) -> List[LexicalToken]:
        tokens: List[LexicalToken] = []
        i = 0
        while i < len(self._buffer):
            c = self._buffer[i]

            if self._pending_newline:
                indent = 0
                j = i
                while j < len(self._buffer) and self._buffer[j] == " ":
                    indent += 1
                    j += 1
                if j < len(self._buffer) and self._buffer[j] != "\n":
                    current = self._indent_stack[-1]
                    if indent > current:
                        tokens.append(LexicalToken(TokenType.NEWLINE, "\n", self._token_count))
                        self._token_count += 1
                        tokens.append(LexicalToken(TokenType.INDENT, "", self._token_count))
                        self._token_count += 1
                        self._indent_stack.append(indent)
                        i = j
                        c = self._buffer[i]
                    elif indent < current:
                        tokens.append(LexicalToken(TokenType.NEWLINE, "\n", self._token_count))
                        self._token_count += 1
                        while self._indent_stack and self._indent_stack[-1] > indent:
                            self._indent_stack.pop()
                            tokens.append(LexicalToken(TokenType.DEDENT, "", self._token_count))
                            self._token_count += 1
                        i = j
                        c = self._buffer[i]
                    else:
                        tokens.append(LexicalToken(TokenType.NEWLINE, "\n", self._token_count))
                        self._token_count += 1
                        i = j
                        c = self._buffer[i]
                    self._pending_newline = False
                elif j < len(self._buffer) and self._buffer[j] == "\n":
                    i = j + 1
                    continue
                else:
                    self._saved = self._buffer[i:]
                    self._buffer = []
                    return tokens

            if c == "\n":
                self._pending_newline = True
                i += 1
                continue

            if c in " \t\r\f":
                i += 1
                continue

            if c.isalpha() or c == "_":
                start = i
                i += 1
                while i < len(self._buffer) and (self._buffer[i].isalnum() or self._buffer[i] == "_"):
                    i += 1
                if i >= len(self._buffer):
                    self._saved = self._buffer[start:]
                    self._buffer = []
                    return tokens
                value = "".join(self._buffer[start:i])
                token_type = _KEYWORD_MAP.get(value, TokenType.IDENTIFIER)
                tokens.append(LexicalToken(token_type, value, self._token_count))
                self._token_count += 1
                continue

            if c.isdigit():
                start = i
                i += 1
                while i < len(self._buffer) and (self._buffer[i].isdigit() or self._buffer[i] == "."):
                    if self._buffer[i] == "." and i + 1 < len(self._buffer) and not self._buffer[i + 1].isdigit():
                        break
                    i += 1
                if i >= len(self._buffer):
                    self._saved = self._buffer[start:]
                    self._buffer = []
                    return tokens
                if self._buffer[i - 1] == ".":
                    self._saved = self._buffer[start:]
                    self._buffer = []
                    return tokens
                value = "".join(self._buffer[start:i])
                tokens.append(LexicalToken(TokenType.NUMBER, value, self._token_count))
                self._token_count += 1
                continue

            if c in '"\'':
                quote = c
                start = i
                i += 1
                while i < len(self._buffer):
                    if self._buffer[i] == "\\":
                        i += 2
                    elif self._buffer[i] == quote:
                        i += 1
                        break
                    else:
                        i += 1
                else:
                    self._saved = self._buffer[start:]
                    self._buffer = []
                    return tokens
                value = "".join(self._buffer[start:i])
                tokens.append(LexicalToken(TokenType.STRING, value, self._token_count))
                self._token_count += 1
                continue

            if c == "#":
                start = i
                i += 1
                while i < len(self._buffer) and self._buffer[i] != "\n":
                    i += 1
                if i >= len(self._buffer):
                    self._buffer = []
                    return tokens
                value = "".join(self._buffer[start:i])
                tokens.append(LexicalToken(TokenType.COMMENT, value, self._token_count))
                self._token_count += 1
                continue

            if c == "(":
                tokens.append(LexicalToken(TokenType.LPAREN, "(", self._token_count))
                self._token_count += 1
                i += 1
            elif c == ")":
                tokens.append(LexicalToken(TokenType.RPAREN, ")", self._token_count))
                self._token_count += 1
                i += 1
            elif c == ",":
                tokens.append(LexicalToken(TokenType.COMMA, ",", self._token_count))
                self._token_count += 1
                i += 1
            elif c == ":":
                tokens.append(LexicalToken(TokenType.COLON, ":", self._token_count))
                self._token_count += 1
                i += 1
            elif c == "+":
                tokens.append(LexicalToken(TokenType.PLUS, "+", self._token_count))
                self._token_count += 1
                i += 1
            elif c == "-":
                tokens.append(LexicalToken(TokenType.MINUS, "-", self._token_count))
                self._token_count += 1
                i += 1
            elif c == "*":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "*":
                    tokens.append(LexicalToken(TokenType.DOUBLESTAR, "**", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    tokens.append(LexicalToken(TokenType.STAR, "*", self._token_count))
                    self._token_count += 1
            elif c == "/":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "/":
                    tokens.append(LexicalToken(TokenType.DOUBLESLASH, "//", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    tokens.append(LexicalToken(TokenType.SLASH, "/", self._token_count))
                    self._token_count += 1
            elif c == "%":
                tokens.append(LexicalToken(TokenType.PERCENT, "%", self._token_count))
                self._token_count += 1
                i += 1
            elif c == "=":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "=":
                    tokens.append(LexicalToken(TokenType.EQEQ, "==", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    tokens.append(LexicalToken(TokenType.EQ, "=", self._token_count))
                    self._token_count += 1
            elif c == "!":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "=":
                    tokens.append(LexicalToken(TokenType.NE, "!=", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    i += 1
            elif c == "<":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "=":
                    tokens.append(LexicalToken(TokenType.LE, "<=", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    tokens.append(LexicalToken(TokenType.LT, "<", self._token_count))
                    self._token_count += 1
            elif c == ">":
                i += 1
                if i < len(self._buffer) and self._buffer[i] == "=":
                    tokens.append(LexicalToken(TokenType.GE, ">=", self._token_count))
                    self._token_count += 1
                    i += 1
                else:
                    tokens.append(LexicalToken(TokenType.GT, ">", self._token_count))
                    self._token_count += 1
            elif c == ".":
                tokens.append(LexicalToken(TokenType.DOT, ".", self._token_count))
                self._token_count += 1
                i += 1
            else:
                i += 1

        self._buffer = []
        return tokens
