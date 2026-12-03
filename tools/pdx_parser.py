"""Span-aware Paradox Clausewitz script tokenizer and parser."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Token:
    kind: str  # "IDENT", "STRING", "OP", "LBRACE", "RBRACE"
    text: str
    start: int
    end: int
    line: int


@dataclass
class Node:
    key: str | None
    op: str | None
    value: str | list["Node"] | None
    start: int
    end: int
    value_start: int
    value_end: int
    line: int


OPERATORS = ("<=", ">=", "!=", "?=", "=", "<", ">")


def read_text_lossless(path: Path) -> tuple[str, str]:
    """Read text preserving exact newline characters; return (text, encoding)."""
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8"), "utf-8-sig"
    for enc in ("utf-8", "cp1252"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    n = len(text)
    i = 0
    line = 1

    while i < n:
        ch = text[i]

        if ch in " \t\r":
            i += 1
            continue
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch == "#":
            j = text.find("\n", i)
            if j == -1:
                break
            i = j
            continue
        if ch == "{":
            tokens.append(Token("LBRACE", "{", i, i + 1, line))
            i += 1
            continue
        if ch == "}":
            tokens.append(Token("RBRACE", "}", i, i + 1, line))
            i += 1
            continue
        if ch == '"':
            start = i
            start_line = line
            i += 1
            while i < n:
                c = text[i]
                if c == "\\" and i + 1 < n:
                    if text[i + 1] == "\n":
                        line += 1
                    i += 2
                    continue
                if c == "\n":
                    line += 1
                if c == '"':
                    i += 1
                    break
                i += 1
            tokens.append(Token("STRING", text[start:i], start, i, start_line))
            continue

        matched_op = None
        for op in OPERATORS:
            if text.startswith(op, i):
                matched_op = op
                break
        if matched_op is not None:
            tokens.append(Token("OP", matched_op, i, i + len(matched_op), line))
            i += len(matched_op)
            continue

        start = i
        while i < n and text[i] not in ' \t\r\n{}#="<>!?':
            i += 1
        if i == start:
            # Standalone punctuation such as '!' or '?' not followed by '='
            i += 1
        tokens.append(Token("IDENT", text[start:i], start, i, line))

    return tokens


def check_brace_balance(text: str) -> tuple[bool, list[str]]:
    errors: list[str] = []
    stack: list[int] = []
    n = len(text)
    i = 0
    line = 1
    in_string = False
    string_start_line = 1

    while i < n:
        ch = text[i]
        if in_string:
            if ch == "\\" and i + 1 < n:
                if text[i + 1] == "\n":
                    line += 1
                i += 2
                continue
            if ch == "\n":
                line += 1
            elif ch == '"':
                in_string = False
            i += 1
            continue

        if ch == "#":
            j = text.find("\n", i)
            if j == -1:
                break
            i = j
            continue
        if ch == '"':
            in_string = True
            string_start_line = line
            i += 1
            continue
        if ch == "\n":
            line += 1
        elif ch == "{":
            stack.append(line)
        elif ch == "}":
            if not stack:
                errors.append(f"Unexpected closing brace '}}' at line {line}")
            else:
                stack.pop()
        i += 1

    if in_string:
        errors.append(f"Unterminated string literal starting at line {string_start_line}")
    for open_line in stack:
        errors.append(f"Unclosed opening brace '{{' from line {open_line}")
    return len(errors) == 0, errors


def _parse_block(tokens: list[Token], pos: int, expect_rbrace: bool) -> tuple[list[Node], int, int]:
    nodes: list[Node] = []
    n = len(tokens)
    close_end = tokens[-1].end if tokens else 0

    while pos < n:
        tok = tokens[pos]
        if tok.kind == "RBRACE":
            if expect_rbrace:
                return nodes, pos + 1, tok.end
            pos += 1
            continue

        if tok.kind in ("IDENT", "STRING") and pos + 1 < n and tokens[pos + 1].kind == "OP":
            op_tok = tokens[pos + 1]
            if pos + 2 < n:
                val_tok = tokens[pos + 2]
                if val_tok.kind == "LBRACE":
                    children, pos, block_end = _parse_block(tokens, pos + 3, True)
                    nodes.append(
                        Node(
                            key=tok.text,
                            op=op_tok.text,
                            value=children,
                            start=tok.start,
                            end=block_end,
                            value_start=val_tok.start,
                            value_end=block_end,
                            line=tok.line,
                        )
                    )
                    continue
                if val_tok.kind in ("IDENT", "STRING"):
                    nodes.append(
                        Node(
                            key=tok.text,
                            op=op_tok.text,
                            value=val_tok.text,
                            start=tok.start,
                            end=val_tok.end,
                            value_start=val_tok.start,
                            value_end=val_tok.end,
                            line=tok.line,
                        )
                    )
                    pos += 3
                    continue
            nodes.append(
                Node(
                    key=tok.text,
                    op=op_tok.text,
                    value=None,
                    start=tok.start,
                    end=op_tok.end,
                    value_start=op_tok.end,
                    value_end=op_tok.end,
                    line=tok.line,
                )
            )
            pos += 2
            continue

        if tok.kind == "LBRACE":
            children, pos, block_end = _parse_block(tokens, pos + 1, True)
            nodes.append(
                Node(
                    key=None,
                    op="=",
                    value=children,
                    start=tok.start,
                    end=block_end,
                    value_start=tok.start,
                    value_end=block_end,
                    line=tok.line,
                )
            )
            continue

        nodes.append(
            Node(
                key=tok.text,
                op=None,
                value=None,
                start=tok.start,
                end=tok.end,
                value_start=tok.start,
                value_end=tok.end,
                line=tok.line,
            )
        )
        pos += 1

    return nodes, pos, close_end


def parse_text(text: str) -> list[Node]:
    tokens = tokenize(text)
    nodes, _, _ = _parse_block(tokens, 0, False)
    return nodes


def parse_file(path: Path) -> list[Node]:
    text, _ = read_text_lossless(path)
    return parse_text(text)


def strip_quotes(value: str | None) -> str:
    if value is None:
        return ""
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return value


def children_of(node: Node) -> list[Node]:
    return node.value if isinstance(node.value, list) else []


def get_nodes(nodes: Iterable[Node], key: str) -> list[Node]:
    return [n for n in nodes if n.key == key]


def first_scalar(nodes: Iterable[Node], key: str, default: str | None = None) -> str | None:
    for n in nodes:
        if n.key == key and isinstance(n.value, str):
            return strip_quotes(n.value)
    return default


def walk_nodes(nodes: Iterable[Node]) -> Iterable[Node]:
    for n in nodes:
        yield n
        if isinstance(n.value, list):
            yield from walk_nodes(n.value)
