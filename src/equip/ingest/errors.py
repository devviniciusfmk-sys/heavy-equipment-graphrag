"""Failures that name the file and the line."""

from __future__ import annotations


class ParseError(Exception):
    """A source line does not match the corpus format."""

    def __init__(self, path: str, line: int, message: str) -> None:
        self.path = path
        self.line = line
        self.message = message
        super().__init__(f"{path}:{line}: {message}")
