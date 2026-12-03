"""Adapter: ruamel.yaml behind the DocumentStore interface (04 §4.2, §4.3)."""

import io
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, override

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap
from ruamel.yaml.error import MarkedYAMLError, YAMLError

from mytrello.domain.errors import FileLocation, UnparsableFileError

CRLF = "\r\n"
LF = "\n"
ENCODING = "utf-8"
ENCODING_WITH_BOM = "utf-8-sig"
TEMP_PREFIX = ".mt-"
TEMP_SUFFIX = ".tmp"
NO_LINE_WRAP = 4096
MAPPING_INDENT = 2
SEQUENCE_INDENT = 4
SEQUENCE_OFFSET = 2


@dataclass
class YamlDocument:
    """Parsed content of one data file (round-trip mapping) and its line ending."""

    data: Any = field(default_factory=CommentedMap)
    newline: str = CRLF


class DocumentStore(Protocol):
    """Reads and writes YAML documents; the only place that knows the YAML library."""

    def read(self, path: Path) -> YamlDocument:
        """Read and parse the file; raise UnparsableFileError if it is not valid."""
        ...

    def write(self, path: Path, document: YamlDocument) -> None:
        """Write the document atomically, keeping its line ending."""
        ...

    def render(self, document: YamlDocument) -> str:
        """The document as text in the fixed style, with its line ending."""
        ...


class RuamelDocumentStore(DocumentStore):
    """Adapter: YAML 1.2 round-trip mode, comments and unknown keys preserved."""

    def __init__(self) -> None:
        self._yaml = YAML(typ="rt")
        self._yaml.width = NO_LINE_WRAP
        self._yaml.preserve_quotes = True
        self._yaml.indent(
            mapping=MAPPING_INDENT, sequence=SEQUENCE_INDENT, offset=SEQUENCE_OFFSET
        )

    @override
    def read(self, path: Path) -> YamlDocument:
        text = _decoded(path)
        newline = LF
        if CRLF in text:
            newline = CRLF
        data = self._parsed(path, text.replace(CRLF, LF))
        return YamlDocument(data, newline)

    @override
    def write(self, path: Path, document: YamlDocument) -> None:
        replace_atomically(path, self.render(document).encode(ENCODING))

    @override
    def render(self, document: YamlDocument) -> str:
        return self._dumped(document.data).replace(LF, document.newline)

    def _parsed(self, path: Path, text: str) -> Any:
        try:
            data = self._yaml.load(text)
        except MarkedYAMLError as error:
            raise UnparsableFileError(
                _location(path, error), str(error.problem)
            ) from error
        except YAMLError as error:
            raise UnparsableFileError(FileLocation(path), str(error)) from error
        return _mapping_or_raise(path, data)

    def _dumped(self, data: Any) -> str:
        if not data:
            return ""
        stream = io.StringIO()
        self._yaml.dump(data, stream)
        return stream.getvalue()


def _decoded(path: Path) -> str:
    try:
        return path.read_bytes().decode(ENCODING_WITH_BOM)
    except UnicodeDecodeError as error:
        raise UnparsableFileError(FileLocation(path), "not UTF-8 encoded") from error


def _mapping_or_raise(path: Path, data: Any) -> Any:
    if data is None:
        return CommentedMap()
    if isinstance(data, CommentedMap):
        return data
    raise UnparsableFileError(FileLocation(path), "top level must be a mapping")


def _location(path: Path, error: MarkedYAMLError) -> FileLocation:
    mark = error.problem_mark
    if mark is None:
        return FileLocation(path)
    return FileLocation(path, mark.line + 1, mark.column + 1)


def replace_atomically(path: Path, content: bytes) -> None:
    """Write the file through a temporary file and an atomic replace (04 §4.3)."""
    with tempfile.NamedTemporaryFile(
        "wb", dir=path.parent, prefix=TEMP_PREFIX, suffix=TEMP_SUFFIX, delete=False
    ) as temporary:
        temporary.write(content)
    Path(temporary.name).replace(path)
