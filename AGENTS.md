# TokenFlow — Streaming Token-to-Execution Runtime

TokenFlow — экспериментальный конвейер, выполняющий Python-подобный код из потоковых токенов LLM **без полного декодирования** исходного текста. Каждый фрагмент токена проходит через `Lexer → Parser → Runtime` по мере поступления; завершённые операторы исполняются до генерации остальных токенов.

---

## 1. Быстрый старт для агента

**Не устанавливать пакет.** В проекте нет `pip install -e .` — все тесты и примеры используют `sys.path.insert(0, "..")`.

```powershell
# Все тесты (по порядку; ручные main-runner'ы)
python -m tests.test_lexer
python -m tests.test_parser
python -m tests.test_runtime
python -m tests.test_streaming

# Демо
python examples/streaming_demo.py
python examples/streaming_demo.py --compare
```

---

## 2. Архитектура

```
src/
  token_stream/     — TokenEvent, TokenStream (ABC), ListTokenStream, LlamaCppTokenStream
  lexer/             — IncrementalLexer (char-by-char), TokenFragmentResolver (ABC), VocabularyResolver
  parser/            — AST node types, IncrementalParser (recursive descent with precedence climbing)
  runtime/           — ExecutionRuntime (кастомный интерпретатор), builtins, StreamOutput
  backends/          — CustomBackend (полный pipeline), PythonBackend (адаптер к CPython AST)
  benchmarks/        — BaselineRunner (compile+exec), StreamingBenchmark (latency measurement)
tests/
  test_lexer.py      — 10 тестов
  test_parser.py     — 2 теста
  test_runtime.py    — 3 теста
  test_streaming.py  — 5 тестов (integration)
  test_llama.py      — 1 тест импорта
examples/
  basic.py           — ручной pipeline (без backends)
  streaming_demo.py  — 5 программ + сравнение baseline/streaming
```

### Диаграмма потока данных

```
Token IDs → TokenFragmentResolver.resolve() → bytes (сырой фрагмент)
  → IncrementalLexer.push_fragment(bytes) → List[LexicalToken]
    → IncrementalParser.push_token(token) → ParseResult(status, node)
      → [если COMPLETE] ExecutionRuntime.execute(node)
        → StreamOutput / stdout
```

---

## 3. Детали реализации компонентов

### 3.1 Фрагменты токенов (`src/lexer/fragments.py`)

- `TokenFragment` — неизменяемый датакласс с `token_id: int` и `data: bytes`
- `TokenFragmentResolver` — абстрактный класс с методом `resolve(token_id) -> Optional[TokenFragment]`
- `VocabularyResolver` — конкретная реализация, хранит `Dict[int, bytes]`
  - Загружает словарь из JSON (список или словарь) или TXT (число + строка через пробел)
  - Метод `add_token(token_id, bytes)` для ручного наполнения

### 3.2 Лексер (`src/lexer/incremental_lexer.py`)

**Ключевое отличие от стандартного подхода:** лексер работает **посимвольно**, а не потоко-ориентированно. Сырые байты фрагмента декодируются в строку, символы добавляются во внутренний буфер, и состояние автомата обрабатывает их по одному.

```python
lexer = IncrementalLexer()
t1 = lexer.push_fragment(b"pri")   # [] — сохранено в _saved, буфер опустошён
t2 = lexer.push_fragment(b"nt")    # [] — дописано к _saved
t3 = lexer.push_fragment(b"(x)\n") # [IDENTIFIER:print, LPAREN, IDENTIFIER:x, RPAREN, NEWLINE]
```

**Состояния:**
- `_buffer: List[str]` — текущие необработанные символы
- `_saved: List[str]` — символы незавершённого токена (сохраняются при нехватке символов)
- `_indent_stack: List[int] = [0]` — стек отступов; начинается с `[0]`
- `_pending_newline: bool = False` — флаг, переводящий лексер в режим анализа отступа

**Алгоритм NEWLINE/INDENT/DEDENT (строки 129-166):**
1. При `\n` выставляется `_pending_newline = True`, итерация `continue`
2. При `_pending_newline` и встрече не-пробела:
   - Считаем пробелы `j - i` как `indent`
   - Если `indent > stack.top` → NEWLINE + INDENT, пушим `indent`
   - Если `indent < stack.top` → NEWLINE + множественные DEDENT (pop до match)
   - Если `indent == stack.top` → просто NEWLINE
   - Сбрасываем `_pending_newline = False`
3. Если после пробелов идёт `\n` — пустая строка, `continue`
4. Если буфер кончился — сохраняем остаток `_buffer[i:]` в `_saved`

**Типы токенов (24 шт.):**
`IDENTIFIER`, `NUMBER`, `STRING`, `PLUS`, `MINUS`, `STAR`, `SLASH`, `DOUBLESLASH`, `PERCENT`, `DOUBLESTAR`, `EQ`, `EQEQ`, `NE`, `LT`, `GT`, `LE`, `GE`, `LPAREN`, `RPAREN`, `COLON`, `COMMA`, `NEWLINE`, `INDENT`, `DEDENT`, `DOT`, `KEYWORD_AND`, `KEYWORD_OR`, `KEYWORD_NOT`, `KEYWORD_IF`, `KEYWORD_ELSE`, `KEYWORD_WHILE`, `KEYWORD_FOR`, `KEYWORD_IN`, `KEYWORD_TRUE`, `KEYWORD_FALSE`, `KEYWORD_NONE`, `COMMENT`

**Маппинг ключевых слов (строка 46–58):**
`and`/`or`/`not`/`if`/`else`/`while`/`for`/`in`/`True`/`False`/`None`

**Многознаковые операторы** с lookahead:
- `*` → `<STAR>` / `**` → `<DOUBLESTAR>`
- `/` → `<SLASH>` / `//` → `<DOUBLESLASH>`
- `=` → `<EQ>` / `==` → `<EQEQ>`
- `!` → `<NE>` (только с `=`)
- `<` → `<LT>` / `<=` → `<LE>`
- `>` → `<GT>` / `>=` → `<GE>`

**Числа:** целые и десятичные. Запятая в конце числа (например `3.` в `range(3.)`) сохраняется в `_saved`.

**Строки:** одинарные и двойные кавычки, экранирование `\\`, `\n` и т.д.

**Комментарии:** от `#` до `\n`. Если `\n` не найден, символы сохраняются в `_saved` (строка 239).

**Метод `flush()` (строка 89–106):**
1. Сначала обрабатывает `_saved` через `_flush_partial` (эмитит сырые остатки, если это буквы/цифры/кавычки)
2. Эмитит висящий NEWLINE, если `_pending_newline`
3. Эмитит DEDENT'ы для всех уровней `_indent_stack`, кроме корневого `[0]`

### 3.3 AST (`src/parser/ast.py`)

**Иерархия наследования:**

```
Node
  Statement
    Assignment (target: Variable, value: Expression)
    ExpressionStatement (expression: Expression)
    If (condition: Expression, body: List[Statement], else_body: Optional[List[Statement]])
    While (condition: Expression, body: List[Statement])
  Expression
    Constant (value: Any)
    Variable (name: str)
    BinaryOp (left: Expression, op: BinOp, right: Expression)
    UnaryOp (op: UnaryOp, operand: Expression)
    Call (function: Expression, arguments: List[Expression])
```

**BinOp (16 операторов, строки 6–21):**
`ADD, SUB, MUL, DIV, FLOOR_DIV, MOD, POW, EQ, NE, LT, GT, LE, GE, AND, OR`

**UnaryOp (3 оператора):** `POS, NEG, NOT`

**Важно:** `incremental_parser.py:9` импортирует `UnaryOp as UnaryOpNode, UnaryOp as UnaryOpType` — это алиас для `UnaryOp` из `ast.py`.

### 3.4 Парсер (`src/parser/incremental_parser.py`)

**Состояние:**
```python
self._buffer: List[LexicalToken] = []  # все полученные токены
self._pos: int = 0                     # текущая позиция чтения
self._blocks: List[BlockContext] = []  # стек блоков if/while
self._error_recovery: bool = False     # флаг пропуска ошибок
```

**Вычислительная модель:**
- `push_token(token)` → добавляет в `_buffer`, вызывает `_process()`
- `_process()` (строка 54) — основной цикл:
  1. Если есть `_blocks` — парсит тело блока: DEDENT закрывает блок, INDENT скипается, иначе парсит statement в тело
  2. Иначе парсит top-level: IF, WHILE, или statement
  3. Завершённые операторы собираются в `results`, буфер сдвигается
- `flush()` — при незакрытых блоках принудительно закрывает и возвращает COMPLETE

**`_parse_statement(pos)` — точка входа для парсинга оператора:**

1. `DEDENT` → COMPLETE (consumed=1, node=None) — даёт возможность закрыть блок
2. `NEWLINE` → COMPLETE (consumed=1, node=None) — пустая строка, важный фикс
3. `KEYWORD_IF`/`KEYWORD_WHILE` → INCOMPLETE (передаёт управление наверх в `_process`)
4. Пробует `_try_parse_assignment(pos)`:
   - Ищет `IDENTIFIER EQ expression NEWLINE`
   - Строгий NEWLINE после выражения
   - Если нет NEWLINE → ERROR
5. Пробует `_try_parse_expression_statement(pos)`:
   - `expression NEWLINE` или `expression DEDENT` или `expression INDENT`

**Выражения: precedence climbing (строки 289–322):**

| Уровень | Операторы | Ассоциативность |
|---------|-----------|----------------|
| 1 | `or` | левая |
| 2 | `and` | левая |
| 3 | `==`, `!=`, `<`, `>`, `<=`, `>=` | левая |
| 4 | `+`, `-` | левая |
| 5 | `*`, `/`, `//`, `%` | левая |
| 6 | `**` | **правая** (next_min = prec, не prec+1) |

Унарные: `-`, `+`, `not` — рекурсивный вызов `_parse_unary`.

**Атомы (`_parse_atom`, строка 359):**
- `NUMBER` → `Constant(int/float)`
- `STRING` → `Constant(str)` с unescape
- `KEYWORD_TRUE/FALSE/NONE` → `Constant(True/False/None)`
- `IDENTIFIER` → если следующий `LPAREN` → `Call(f=Variable(name), args=[...])`, иначе `Variable(name)`
- `LPAREN expression RPAREN` → группировка

**Блоки if/else/while:**
- `_parse_if()` / `_parse_while()` парсит условие, проверяет COLON, NEWLINE, INDENT
- Создаёт `BlockContext`, пушит в `_blocks`, возвращает INCOMPLETE
- Тело блока парсится в `_process()` при последующих вызовах (строка 60–83)
- DEDENT снимает блок со стека, создаёт If/While-узел с накопленным `body`

**Важно:** `_make_block_node` не обрабатывает `else` — создаёт `If` с `body`, без `else_body`. Для поддержки `else` нужно расширять.

### 3.5 Runtime (`src/runtime/runtime.py`)

**`ExecutionRuntime`:**
- Хранит `variables: Dict[str, Any]`, `output: StreamOutput`, `_builtins: Dict[str, Callable]`
- `execute(node)` — диспетчеризация по типу: `list` → последовательно, `Statement` → `_execute_statement`, `Expression` → `_evaluate`
- `_execute_statement`: Assignment (запись в variables + событие), ExpressionStatement (evaluate), If (условие + true/false branch), While (цикл с max 1000 итераций)
- `_evaluate`: Constant, Variable (переменная → из variables, builtin → из _builtins), BinaryOp, UnaryOp, Call (вычисление аргументов → вызов)
- **print** (строка 66–74): пишет и в `StreamOutput.lines`, и в `sys.stdout`

**События runtime (`RuntimeEventType`):**
`ASSIGN`, `CALL`, `BINOP`, `UNARYOP`, `VARIABLE_GET`, `CONSTANT`, `IF_CONDITION`, `IF_BRANCH`, `WHILE_ITERATION`, `OUTPUT`, `ERROR`

**`StreamOutput`:**
- `lines: List[str]` — аккумулятор вывода
- `get_output()` → `"".join(lines)` (без дополнительных разделителей)
- `clear()` — сброс

### 3.6 Builtins (`src/runtime/builtins.py`)

```python
BUILTINS = {"print", "len", "range", "input", "int", "float", "str", "type"}
```

**Важные детали:**
- `print` — дублирован: в `ExecutionRuntime` (через `StreamOutput`) и в `BUILTINS` (через `sys.stdout`). При инициализации `ExecutionRuntime.__init__` регистрирует `_make_print()` отдельно, а `print` из BUILTINS пропускает (строка 60).
- `range` возвращает `list`, не `range()` — важно для вычислений
- `len` — кастомная реализация с проверкой `__len__` и типов
- `type` возвращает `type(obj).__name__` (строку), не объект типа

### 3.7 CustomBackend (`src/backends/custom_backend.py`)

**Поток исполнения `push_fragment(fragment: bytes) -> Optional[str]`:**

```
1. Эмитит TOKEN_RECEIVED
2. lexer.push_fragment(fragment) → List[LexicalToken]
3. Для каждого токена:
   a. Эмитит LEXER_TOKEN
   b. parser.push_token(lt) → ParseResult
   c. Если COMPLETE + node:
      - Эмитит STATEMENT_COMPLETED, EXECUTION_STARTED
      - runtime.execute(result.node)
      - На ошибку → ERROR, return str(e)
   d. Если ERROR → return message
4. return None
```

**ИСТОРИЯ БАГА (важно, строка 87–95):**
Раньше после `runtime.execute(result.node)` стоял `return None`, что прерывало цикл на первом же завершённом операторе. Остальные токены фрагмента терялись. Баг исправлен — `return None` удалён.

**`flush()` (строка 103–125):**
1. `lexer.flush()` — получает остаточные NEWLINE, DEDENT
2. Прогоняет каждый токен через parser (исполнение при COMPLETE)
3. `parser.flush()` — закрывает незавершённые блоки
4. Возвращает None или ошибку

**События pipeline (`PipelineEventType`):**
`TOKEN_RECEIVED`, `LEXER_TOKEN`, `STATEMENT_COMPLETED`, `EXECUTION_STARTED`, `EXECUTION_FINISHED`, `OUTPUT`, `ERROR`

**Связь с runtime (строка 51–55):**
`set_event_callback` ставит callback на pipeline _и_ на runtime. Все runtime-события (ASSIGN, CALL и т.д.) пробрасываются как `EXECUTION_FINISHED` с `data=RuntimeEvent`. Это может вызвать дублирование событий, если не фильтровать.

### 3.8 PythonBackend (`src/backends/python_backend.py`)

Адаптер между кастомным pipeline и CPython AST.

- Использует те же `IncrementalLexer` + `IncrementalParser`
- `_execute_node(node)` конвертирует кастомный AST → `py_ast.AST`, компилирует через `compile()` и `exec()` в изолированном `_global_ns`
- **Важно:** `PythonBackend.flush()` и `push_fragment()` продолжают цикл после выполнения (нет бага с `return` из CustomBackend)
- `get_output()` возвращает `"\n".join(self._output)` — в отличие от `StreamOutput.get_output()` (конкатенация без разделителей)
- Builtins: свой `_capture_print` + `len, range, int, float, str, type` из `builtins`

**`_to_python_ast()` mapping:**
| Custom AST | Python AST |
|---|---|
| Constant | py_ast.Constant |
| Variable | py_ast.Name (Load) |
| BinaryOp | py_ast.BinOp |
| UnaryOp | py_ast.UnaryOp |
| Call | py_ast.Call |
| Assignment | py_ast.Assign (со Store) |
| ExpressionStatement | py_ast.Expr |
| If | py_ast.If |
| While | py_ast.While |

### 3.9 Token Stream (`src/token_stream/`)

**`TokenEvent`:** `token_id: int, position: int`
**`TokenStream(ABC)`:** `__iter__() -> Iterator[TokenEvent]`, `close()`
**`ListTokenStream`:** простая реализация из списка `List[int]`
**`LlamaCppTokenStream`:** запускает `llama-cli.exe` как subprocess, читает JSON-строки из stdout

Формат вывода `llama-cli` ожидается как JSON с ключом `token_id`. Потенциально нестабильно — зависит от версии llama.cpp. Ищет `llama-cli` по жёстко заданным путям (строка 29-37).

### 3.10 Baseline (`src/benchmarks/baseline.py`)

- Собирает все фрагменты через `VocabularyResolver` в один `bytes`, декодирует в строку
- `compile(source, "<baseline>", "exec")` → `exec(compiled)`
- Захватывает stdout через `io.StringIO`
- Возвращает `{source, error, compile_time_ns, exec_time_ns, total_time_ns, output}`

### 3.11 StreamingBenchmark (`src/benchmarks/streaming.py`)

- `mode="custom"` → `CustomBackend`, `mode="python"` → `PythonBackend`
- Итерирует по `token_ids`, резолвит фрагменты, передаёт в `backend.push_fragment(fragment.data)`
- Замеряет `time_to_first_token`, `time_to_first_statement` (через pipeline events), `total_time_ns`
- Перед запуском НЕ чистит состояние — каждый запуск создаёт новый `StreamingBenchmark`

---

## 4. Тесты

### Стиль

Все тесты — **ручные**. Не pytest, несмотря на `[tool.pytest.ini_options]` в `pyproject.toml`. Каждый файл имеет `if __name__ == "__main__":` с последовательным вызовом тестов. Никаких assert-сообщений, только голый `assert`.

### test_lexer.py (10 тестов)

| Тест | Что проверяет |
|------|--------------|
| `test_simple_identifier` | `print(x)\n` → типы токенов |
| `test_number` | `123\n` → значение NUMBER |
| `test_float` | `3.14\n` → значение "3.14" |
| `test_string` | `"hello"\n` → значение '"hello"' |
| `test_keywords` | `if x > 5:\n    pass\n` → KEYWORD_IF + COLON |
| `test_operator_multi_char` | `x == y\n` → EQEQ |
| `test_comment` | `x = 1  # comment\n` → COMMENT |
| `test_lexer_accumulates_fragments` | 3 фрагмента: `pri` → `nt` → `(x)\n` → полный print |
| `test_lexer_string_split` | `"hel` → `lo"\n` → строка "hello" |
| `test_indent_dedent` | `if x > 5:\n    print(x)\nprint(y)\n` → INDENT + DEDENT |
| `test_arithmetic` | `x = 10 + 20 * 3\n` → все типы |

### test_parser.py (2 теста)

| Тест | Что проверяет |
|------|--------------|
| `test_simple_assignment` | `x = 10\n` → Assignment(Variable(x), Constant(10)) |
| `test_arithmetic_expression` | `x = 1 + 2 * 3\n` → приоритет операций |

### test_runtime.py (3 теста)

| Тест | Что проверяет |
|------|--------------|
| `test_execute_assignment` | `x = 42` → variables["x"] == 42 |
| `test_execute_print` | `print("hello")` → output содержит "hello" |
| `test_complex_execution` | `x = 10`, `y = x + 20`, `result = y` → result == 30 |

### test_streaming.py (5 тестов)

| Тест | Что проверяет |
|------|--------------|
| `test_custom_backend_simple` | 4 байтовых фрагмента: `x` ` =` ` 10` `\n` → x == 10 |
| `test_custom_backend_print` | 2 фрагмента: `print("hello")` `\n` → hello в output |
| `test_python_backend` | 6 фрагментов → ошибок нет |
| `test_streaming_assign_then_execute` | `x = 10\nprint(x)\n` по 3 байта → output содержит 10 |
| `test_streaming_if` | `if 1 > 0:\n    print(42)\n` по 4 байта → output содержит 42 |

### test_llama.py (1 тест)

Просто проверяет импорт `LlamaCppTokenStream`.

---

## 5. Примеры

### basic.py (строка 19)

Посимвольный ручной pipeline (2 байта за раз). Показывает каждый шаг: лексер, парсер, runtime. Использует `lexer.flush()` и `parser.flush()` вручную.

### streaming_demo.py

5 тестовых программ:

| Имя | Код |
|-----|-----|
| test1 | `x = 10\n` `print(x)\n` |
| test2 | `x = 10\n` `y = 20\n` `print(x + y)\n` |
| test3 | `x = 10\n` `if x > 5:\n` `    print(42)\n` |
| test4 | `x = 0\n` `while x < 3:\n` `    print(x)\n` `    x = x + 1\n` |
| test5 | `print("hello world")\n` |

`--compare` запускает benchmark test2 через BaselineRunner и StreamingBenchmark (custom + python).

---

## 6. Критические баги (не восстанавливать)

### Баг #1: `CustomBackend.push_fragment` — ранний return

**Было:**
```python
try:
    self.runtime.execute(result.node)
except Exception as e:
    ...
    return str(e)
return None   # <--- ПРЕРЫВАЕТ ЦИКЛ
```

**Исправление:** убрать `return None` (строки 96–97 файла). Метод должен продолжать обрабатывать остальные токены фрагмента.

**Симптом:** первый завершённый оператор во фрагменте выполняется, но остальные токены теряются. Например, фрагмент `b"y = 20\nprint(x + y)\n"` выполнит только `y = 20`.

### Баг #2: Парсер не обрабатывает standalone NEWLINE

**Симптом:** после завершения оператора (например `y = 20\n`) при добавлении следующего фрагмента парсер не может определить конец оператора, если на верхнем уровне токена оказывается NEWLINE.

**Исправление:** в `_parse_statement` (строка 220–221) добавлена проверка:
```python
if tok.type == TokenType.NEWLINE:
    return ParseResult(Status.COMPLETE, consumed=1)
```

---

## 7. Нюансы и подводные камни

### Импорты

Все модули импортируют друг друга через абсолютный путь `from src.xxx import ...` **без** установленного пакета. Это работает благодаря `sys.path.insert(0, "..")` в точках входа (тесты, примеры).

### `incremental_parser.py:9`
```python
from src.parser.ast import (
    ..., UnaryOp as UnaryOpNode, UnaryOp as UnaryOpType, ...
)
```
Два алиаса на один класс — исторически сложилось.

### `runtime.py:136–144`
Поиск переменной сначала в `self.variables`, потом в `self._builtins`. Переменные имеют приоритет над builtins: если сделать `print = 42`, runtime вернёт 42, а не функцию.

### `runtime.py:124`
Циклы While ограничены 1000 итераций (`_max_while_iterations`).

### `streaming_demo.py:50`
`time.sleep(0.05)` между фрагментами — только для визуализации. В реальном использовании задержка не нужна.

### `baseline.py:38–41`
Перехват stdout через `sys.stdout = captured`. Если хост-код тоже использует stdout (например, демо), вывод может смешиваться.

### `PythonBackend.get_output()` vs `ExecutionRuntime.output.get_output()`
- PythonBackend: `"\n".join(self._output)` — строки через `\n`
- StreamOutput: `"".join(self.lines)` — простая конкатенация

---

## 8. Команды

```powershell
# Тесты
python -m tests.test_lexer
python -m tests.test_parser
python -m tests.test_runtime
python -m tests.test_streaming

# Демо
python examples/streaming_demo.py
python examples/streaming_demo.py --compare
python examples/basic.py

# Бенчмарки
# StreamingBenchmark + compare_modes() — через код, shell-команды нет
```

---

## 9. Производительность

| Режим | 3 statements | Примечание |
|-------|-------------|-----------|
| Baseline (decode+compile+exec) | ~0.09 ms | Полный декод, стандартный CPython |
| Streaming Custom Runtime | ~1.07 ms | ~12x overhead |
| Streaming Python Backend | ~1.14 ms | ~13x overhead |

O(n) overhead ожидаем для Python reference implementation. Реальная ценность — `time_to_first_output` против total latency при работе с LLM-генерацией (где latency модели ~секунды и dominates).
