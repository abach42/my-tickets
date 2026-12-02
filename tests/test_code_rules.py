"""AST rule test of 09 §9.5 (plus the size limits of 9.4): no else, short and flat."""

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CHECKED_DIRECTORIES = (ROOT / "src", ROOT / "tests")
MAX_STATEMENTS = 15
MAX_NESTING = 2
MAX_CLASS_LINES = 150
MAX_MODULE_LINES = 300
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
DEFINITIONS = (*FUNCTIONS, ast.ClassDef)
NESTING_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.Try,
    ast.TryStar,
    ast.With,
    ast.AsyncWith,
    ast.Match,
)


def violations_in(source: str) -> list[str]:
    tree = ast.parse(source)
    found = list(_branch_violations(tree))
    found.extend(_function_violations(tree))
    found.extend(_size_violations(tree, source))
    return found


def _size_violations(tree: ast.AST, source: str) -> Iterator[str]:
    lines = len(source.splitlines())
    if lines > MAX_MODULE_LINES:
        yield f"module has {lines} lines"
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    for node in classes:
        length = (node.end_lineno or node.lineno) - node.lineno + 1
        if length > MAX_CLASS_LINES:
            yield f"line {node.lineno}: class {node.name} has {length} lines"


def _branch_violations(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        yield from _else_violations(node)
        yield from _wildcard_violations(node)


def _else_violations(node: ast.AST) -> Iterator[str]:
    line = getattr(node, "lineno", 0)
    if isinstance(node, ast.IfExp):
        yield f"line {line}: conditional expression"
    if isinstance(node, ast.If | ast.For | ast.AsyncFor | ast.While) and node.orelse:
        yield f"line {line}: else / elif"
    if isinstance(node, ast.Try | ast.TryStar) and node.orelse:
        yield f"line {line}: try else"


def _wildcard_violations(node: ast.AST) -> Iterator[str]:
    if not isinstance(node, ast.match_case):
        return
    if not _is_wildcard(node.pattern):
        return
    if _only_raises(node.body):
        return
    yield f"line {node.pattern.lineno}: match wildcard that does not raise"


def _is_wildcard(pattern: ast.pattern) -> bool:
    return isinstance(pattern, ast.MatchAs) and pattern.pattern is None


def _only_raises(body: list[ast.stmt]) -> bool:
    return len(body) == 1 and isinstance(body[0], ast.Raise)


def _function_violations(tree: ast.AST) -> Iterator[str]:
    for node in ast.walk(tree):
        if not isinstance(node, FUNCTIONS):
            continue
        yield from _length_violations(node)
        yield from _nesting_violations(node)


def _length_violations(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> Iterator[str]:
    count = sum(
        _statement_count(statement) for statement in _body_without_docstring(function)
    )
    if count <= MAX_STATEMENTS:
        return
    yield f"line {function.lineno}: {function.name} has {count} statements"


def _body_without_docstring(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> list[ast.stmt]:
    if ast.get_docstring(function) is None:
        return function.body
    return function.body[1:]


def _statement_count(statement: ast.stmt) -> int:
    if isinstance(statement, DEFINITIONS):
        return 1
    children = [
        child
        for child in ast.iter_child_nodes(statement)
        if isinstance(child, ast.stmt)
    ]
    handlers = [
        child
        for child in ast.iter_child_nodes(statement)
        if isinstance(child, ast.excepthandler)
    ]
    nested = [inner for handler in handlers for inner in handler.body]
    return 1 + sum(_statement_count(child) for child in children + nested)


def _nesting_violations(
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> Iterator[str]:
    depth = _deepest_nesting(function.body)
    if depth <= MAX_NESTING:
        return
    yield f"line {function.lineno}: {function.name} nests {depth} levels deep"


def _deepest_nesting(body: list[ast.stmt]) -> int:
    return max((_nesting_of(statement) for statement in body), default=0)


def _nesting_of(statement: ast.stmt) -> int:
    if isinstance(statement, DEFINITIONS):
        return 0
    inner = _deepest_nesting(_inner_statements(statement))
    if isinstance(statement, NESTING_NODES):
        return 1 + inner
    return inner


def _inner_statements(statement: ast.stmt) -> list[ast.stmt]:
    children = [
        child
        for child in ast.iter_child_nodes(statement)
        if isinstance(child, ast.stmt)
    ]
    blocks = [
        child
        for child in ast.iter_child_nodes(statement)
        if isinstance(child, ast.excepthandler | ast.match_case)
    ]
    return children + [inner for block in blocks for inner in block.body]


def python_files() -> list[Path]:
    return sorted(
        path for directory in CHECKED_DIRECTORIES for path in directory.rglob("*.py")
    )


@pytest.mark.parametrize(
    "path", python_files(), ids=lambda path: path.relative_to(ROOT).as_posix()
)
def test_file_follows_the_code_rules(path: Path) -> None:
    source = path.read_text(encoding="utf-8")

    found = violations_in(source)

    assert found == []


def test_else_is_reported() -> None:
    source = "if a:\n    b()\nelse:\n    c()\n"

    assert violations_in(source) == ["line 1: else / elif"]


def test_elif_is_reported() -> None:
    source = "if a:\n    b()\nelif c:\n    d()\n"

    assert violations_in(source) == ["line 1: else / elif"]


def test_conditional_expression_is_reported() -> None:
    source = "x = 1 if a else 2\n"

    assert violations_in(source) == ["line 1: conditional expression"]


def test_loop_else_is_reported() -> None:
    source = "for a in b:\n    c()\nelse:\n    d()\nwhile a:\n    b()\nelse:\n    c()\n"

    assert violations_in(source) == ["line 1: else / elif", "line 5: else / elif"]


def test_try_else_is_reported() -> None:
    source = "try:\n    a()\nexcept E:\n    b()\nelse:\n    c()\n"

    assert violations_in(source) == ["line 1: try else"]


def test_match_wildcard_that_does_not_raise_is_reported() -> None:
    source = "match a:\n    case 1:\n        b()\n    case _:\n        c()\n"

    assert violations_in(source) == ["line 4: match wildcard that does not raise"]


def test_match_wildcard_that_raises_is_accepted() -> None:
    source = "match a:\n    case 1:\n        b()\n    case _:\n        raise E\n"

    assert violations_in(source) == []


def test_long_function_is_reported() -> None:
    body = "".join(f"    a{index} = {index}\n" for index in range(16))
    source = f"def f():\n{body}"

    assert violations_in(source) == ["line 1: f has 16 statements"]


def test_deep_nesting_is_reported() -> None:
    source = "def f():\n for a in b:\n  if a:\n   if c:\n    d()\n"

    assert violations_in(source) == ["line 1: f nests 3 levels deep"]


def test_long_class_is_reported() -> None:
    body = "".join(f"    a{index} = {index}\n" for index in range(150))
    source = f"class C:\n{body}"

    assert violations_in(source) == ["line 1: class C has 151 lines"]


def test_long_module_is_reported() -> None:
    source = "a = 1\n" * 301

    assert violations_in(source) == ["module has 301 lines"]


def test_guard_clauses_are_accepted() -> None:
    source = "def f(a):\n    if not a:\n        return 0\n    return 1\n"

    assert violations_in(source) == []
