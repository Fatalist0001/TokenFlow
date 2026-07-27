import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.lexer.incremental_lexer import IncrementalLexer, TokenType


def test_simple_identifier():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"print(x)\n")
    types = [t.type for t in tokens]
    assert TokenType.IDENTIFIER in types
    assert TokenType.LPAREN in types
    assert TokenType.RPAREN in types


def test_number():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"123\n")
    nums = [t for t in tokens if t.type == TokenType.NUMBER]
    assert len(nums) == 1
    assert nums[0].value == "123"


def test_float():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"3.14\n")
    nums = [t for t in tokens if t.type == TokenType.NUMBER]
    assert len(nums) == 1
    assert nums[0].value == "3.14"


def test_string():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b'"hello"\n')
    strings = [t for t in tokens if t.type == TokenType.STRING]
    assert len(strings) == 1
    assert strings[0].value == '"hello"'


def test_keywords():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"if x > 5:\n    pass\n")
    types = [t.type for t in tokens]
    assert TokenType.KEYWORD_IF in types
    assert TokenType.COLON in types


def test_operator_multi_char():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"x == y\n")
    types = [t.type for t in tokens]
    assert TokenType.EQEQ in types


def test_comment():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"x = 1  # comment\n")
    types = [t.type for t in tokens]
    assert TokenType.COMMENT in types


def test_lexer_accumulates_fragments():
    lexer = IncrementalLexer()
    t1 = lexer.push_fragment(b"pri")
    assert len(t1) == 0
    t2 = lexer.push_fragment(b"nt")
    assert len(t2) == 0
    t3 = lexer.push_fragment(b"(x)\n")
    assert any(t.type == TokenType.IDENTIFIER and t.value == "print" for t in t3)
    assert any(t.type == TokenType.LPAREN for t in t3)
    assert any(t.type == TokenType.RPAREN for t in t3)


def test_lexer_string_split():
    lexer = IncrementalLexer()
    t1 = lexer.push_fragment(b'"hel')
    assert len(t1) == 0
    t2 = lexer.push_fragment(b'lo"\n')
    strings = [t for t in t2 if t.type == TokenType.STRING]
    assert len(strings) == 1
    assert strings[0].value == '"hello"'


def test_indent_dedent():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"if x > 5:\n    print(x)\nprint(y)\n")
    types = [t.type for t in tokens]
    assert TokenType.INDENT in types
    assert TokenType.DEDENT in types


def test_arithmetic():
    lexer = IncrementalLexer()
    tokens = lexer.push_fragment(b"x = 10 + 20 * 3\n")
    types = [t.type for t in tokens]
    assert TokenType.IDENTIFIER in types
    assert TokenType.EQ in types
    assert TokenType.NUMBER in types
    assert TokenType.PLUS in types
    assert TokenType.STAR in types


if __name__ == "__main__":
    test_simple_identifier()
    test_number()
    test_float()
    test_string()
    test_keywords()
    test_operator_multi_char()
    test_comment()
    test_lexer_accumulates_fragments()
    test_lexer_string_split()
    test_indent_dedent()
    test_arithmetic()
    print("All lexer tests passed!")
