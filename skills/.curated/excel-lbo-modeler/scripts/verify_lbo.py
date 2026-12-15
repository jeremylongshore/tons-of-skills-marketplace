#!/usr/bin/env python3
"""Prove that an .xlsx workbook is formula-linked and recalculates from its inputs.

Standard library only (zipfile + ElementTree). Read-only: the workbook is never
modified. Reports, as JSON:

* numeric constants typed onto calculation sheets (anything but the input sheets);
* formulas that contain literal numbers other than the structural constants;
* references to missing sheets, #REF! references, external links;
* circular references and iterative calculation;
* a recalculation proof: a small evaluator for a formula subset (arithmetic,
  ^, unary minus, %, comparisons, &, SUM, MIN, MAX, AVERAGE, ABS, IF, cross-sheet
  references and ranges) recomputes every formula and compares it with the
  value the file has cached;
* optionally, a perturbation: change one input (``--perturb "Assumptions!E8=+1"``)
  and list which outputs moved.

Usage:
    verify_lbo.py MODEL.xlsx [--input-sheet Assumptions] [--perturb REF=OP]
                  [--outputs-sheet Returns] [--allow-constant N] [--output report.json]

Exit codes: 0 fully linked, 1 findings, 2 unreadable workbook or bad arguments.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

SCHEMA_VERSION = "lbo-verify/v1"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NS_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS_PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
MAX_PART_BYTES = 64 * 1024 * 1024
MAX_RANGE_CELLS = 1_000_000
BLUE_FONTS = {"FF0000FF", "0000FF"}
DEFAULT_ALLOWED_CONSTANTS = (0.0, 1.0)
REL_TOL = 1e-9
ABS_TOL = 1e-9


class WorkbookError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class XLError:
    """An Excel error value such as #DIV/0!."""

    def __init__(self, code: str):
        self.code = code

    def __eq__(self, other: object) -> bool:
        return isinstance(other, XLError) and other.code == self.code

    def __hash__(self) -> int:
        return hash(self.code)

    def __repr__(self) -> str:
        return self.code


class Unsupported(Exception):
    """The formula uses syntax or a function outside the evaluator's subset."""


# --------------------------------------------------------------------------
# Cell references
# --------------------------------------------------------------------------


def col_to_num(letters: str) -> int:
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def num_to_col(n: int) -> str:
    out = ""
    while n:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out


CELL_RE = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)(\d+)")


def cell_name(sheet: str, row: int, column: int) -> str:
    quoted = f"'{sheet}'" if re.search(r"[^A-Za-z0-9_.]", sheet) else sheet
    return f"{quoted}!{num_to_col(column)}{row}"


# --------------------------------------------------------------------------
# Tokenizer and parser for the supported formula subset
# --------------------------------------------------------------------------

_SHEET = r"(?:'(?:[^']|'')+'|[A-Za-z_][A-Za-z0-9_.]*)"
_CELL = r"\$?[A-Za-z]{1,3}\$?\d+"
TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<string>"(?:[^"]|"")*")
  | (?P<error>\#(?:REF!|DIV/0!|VALUE!|NAME\?|N/A|NUM!|NULL!))
  | (?P<ref>(?P<ext>\[[^\]]+\])?(?:(?P<sheet>"""
    + _SHEET
    + r""")!)?
        (?P<c1>"""
    + _CELL
    + r""")(?::(?P<c2>"""
    + _CELL
    + r"""))?(?![A-Za-z0-9_(]))
  | (?P<number>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)
  | (?P<func>[A-Za-z_][A-Za-z0-9_.]*(?=\())
  | (?P<bool>(?:TRUE|FALSE)(?![A-Za-z0-9_]))
  | (?P<extname>\[[^\]]+\][^\s,()]*)
  | (?P<name>[A-Za-z_\\][A-Za-z0-9_.!:$']*)
  | (?P<op><=|>=|<>|[-+*/^&=<>%])
  | (?P<lparen>\()
  | (?P<rparen>\))
  | (?P<comma>,)
    """,
    re.VERBOSE,
)


def tokenize(text: str) -> list[tuple[str, Any, re.Match[str]]]:
    tokens: list[tuple[str, Any, re.Match[str]]] = []
    pos = 0
    while pos < len(text):
        match = TOKEN_RE.match(text, pos)
        if not match:
            raise Unsupported(f"cannot tokenize near {text[pos : pos + 12]!r}")
        kind = match.lastgroup
        if kind == "ref" or match.group("ref"):
            kind = "ref"
        pos = match.end()
        if kind == "ws":
            continue
        tokens.append((kind, match.group(0), match))
    return tokens


def _unquote_sheet(raw: str | None, default: str) -> str:
    if raw is None:
        return default
    if raw.startswith("'"):
        return raw[1:-1].replace("''", "'")
    return raw


def _parse_cell(text: str) -> tuple[int, int]:
    match = CELL_RE.fullmatch(text)
    if not match:
        raise Unsupported(f"bad cell reference {text}")
    return int(match.group(4)), col_to_num(match.group(2))


class Parser:
    def __init__(self, text: str, sheet: str):
        self.tokens = tokenize(text)
        self.i = 0
        self.sheet = sheet

    def peek(self) -> tuple[str, Any, Any] | None:
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self) -> tuple[str, Any, Any]:
        token = self.tokens[self.i]
        self.i += 1
        return token

    def is_op(self, *ops: str) -> bool:
        token = self.peek()
        return token is not None and token[0] == "op" and token[1] in ops

    def parse(self) -> Any:
        node = self.compare()
        if self.peek() is not None:
            raise Unsupported(f"unexpected token {self.peek()[1]!r}")
        return node

    def compare(self) -> Any:
        node = self.concat()
        while self.is_op("=", "<", ">", "<=", ">=", "<>"):
            op = self.take()[1]
            node = ("bin", op, node, self.concat())
        return node

    def concat(self) -> Any:
        node = self.additive()
        while self.is_op("&"):
            self.take()
            node = ("bin", "&", node, self.additive())
        return node

    def additive(self) -> Any:
        node = self.multiplicative()
        while self.is_op("+", "-"):
            op = self.take()[1]
            node = ("bin", op, node, self.multiplicative())
        return node

    def multiplicative(self) -> Any:
        node = self.power()
        while self.is_op("*", "/"):
            op = self.take()[1]
            node = ("bin", op, node, self.power())
        return node

    def power(self) -> Any:
        node = self.unary()
        while self.is_op("^"):
            self.take()
            node = ("bin", "^", node, self.unary())
        return node

    def unary(self) -> Any:
        if self.is_op("-"):
            self.take()
            return ("neg", self.unary())
        if self.is_op("+"):
            self.take()
            return self.unary()
        node = self.primary()
        while self.is_op("%"):
            self.take()
            node = ("pct", node)
        return node

    def primary(self) -> Any:
        token = self.peek()
        if token is None:
            raise Unsupported("formula ended early")
        kind, text, match = self.take()
        if kind == "number":
            return ("num", float(text))
        if kind == "string":
            return ("str", text[1:-1].replace('""', '"'))
        if kind == "bool":
            return ("bool", text.upper() == "TRUE")
        if kind == "error":
            return ("err", text)
        if kind == "ref":
            if match.group("ext"):
                return ("external", text)
            sheet = _unquote_sheet(match.group("sheet"), self.sheet)
            r1, c1 = _parse_cell(match.group("c1"))
            if match.group("c2"):
                r2, c2 = _parse_cell(match.group("c2"))
                return (
                    "range",
                    sheet,
                    min(r1, r2),
                    min(c1, c2),
                    max(r1, r2),
                    max(c1, c2),
                )
            return ("ref", sheet, r1, c1)
        if kind == "func":
            name = text.upper()
            if name.startswith("_XLFN."):
                name = name[6:]
            self.take()  # (
            args: list[Any] = []
            if self.peek() is not None and self.peek()[0] == "rparen":
                self.take()
                return ("func", name, args)
            while True:
                args.append(self.compare())
                token = self.take() if self.peek() is not None else None
                if token is None:
                    raise Unsupported("unclosed function call")
                if token[0] == "rparen":
                    return ("func", name, args)
                if token[0] != "comma":
                    raise Unsupported(f"unexpected {token[1]!r} in arguments")
        if kind == "lparen":
            node = self.compare()
            token = self.take() if self.peek() is not None else None
            if token is None or token[0] != "rparen":
                raise Unsupported("unbalanced parentheses")
            return node
        if kind == "extname":
            return ("external", text)
        if kind == "name":
            return ("name", text)
        raise Unsupported(f"unexpected token {text!r}")


def walk(node: Any):
    yield node
    kind = node[0]
    if kind == "bin":
        yield from walk(node[2])
        yield from walk(node[3])
    elif kind in ("neg", "pct"):
        yield from walk(node[1])
    elif kind == "func":
        for arg in node[2]:
            yield from walk(arg)


def shift_formula(text: str, dr: int, dc: int) -> str:
    """Translate the relative references of a shared formula by (dr, dc)."""
    out: list[str] = []
    pos = 0
    for kind, raw, match in tokenize(text):
        out.append(text[pos : match.start()])
        pos = match.end()
        if kind != "ref" or match.group("ext"):
            out.append(raw)
            continue

        def shift(cell: str) -> str:
            m = CELL_RE.fullmatch(cell)
            column = col_to_num(m.group(2)) + (0 if m.group(1) else dc)
            row = int(m.group(4)) + (0 if m.group(3) else dr)
            return f"{m.group(1)}{num_to_col(column)}{m.group(3)}{row}"

        prefix = f"{match.group('sheet')}!" if match.group("sheet") else ""
        piece = prefix + shift(match.group("c1"))
        if match.group("c2"):
            piece += ":" + shift(match.group("c2"))
        out.append(piece)
    out.append(text[pos:])
    return "".join(out)


# --------------------------------------------------------------------------
# Workbook reading
# --------------------------------------------------------------------------


def _read(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise WorkbookError("MISSING_PART", f"missing OOXML part {name}") from exc
    if info.file_size > MAX_PART_BYTES:
        raise WorkbookError("PART_TOO_LARGE", f"{name} exceeds the size limit")
    return archive.read(info)


def _xml(payload: bytes, name: str) -> ET.Element:
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)\b", payload, flags=re.IGNORECASE):
        raise WorkbookError("UNSAFE_XML", f"DTD or entity declaration in {name}")
    try:
        return ET.fromstring(payload)
    except ET.ParseError as exc:
        raise WorkbookError("INVALID_XML", f"invalid XML in {name}: {exc}") from exc


def _text_of(element: ET.Element) -> str:
    return "".join(t.text or "" for t in element.iter(f"{NS}t"))


def read_workbook(path: Path) -> dict[str, Any]:
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise WorkbookError("UNREADABLE_WORKBOOK", f"{path}: {exc}") from exc
    with archive:
        names = set(archive.namelist())
        workbook = _xml(_read(archive, "xl/workbook.xml"), "xl/workbook.xml")
        rels_root = _xml(_read(archive, "xl/_rels/workbook.xml.rels"), "xl/_rels/workbook.xml.rels")
        rels = {}
        external_rels = []
        for rel in rels_root.findall(f"{NS_PKG}Relationship"):
            rels[rel.get("Id")] = rel.get("Target", "")
            if rel.get("TargetMode", "").lower() == "external" or rel.get("Type", "").endswith("/externalLink"):
                external_rels.append(rel.get("Target", ""))

        strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            sst = _xml(_read(archive, "xl/sharedStrings.xml"), "xl/sharedStrings.xml")
            strings = [_text_of(si) for si in sst.findall(f"{NS}si")]

        blue_styles: set[int] = set()
        if "xl/styles.xml" in names:
            styles = _xml(_read(archive, "xl/styles.xml"), "xl/styles.xml")
            fonts = styles.find(f"{NS}fonts")
            blue_fonts = set()
            if fonts is not None:
                for index, font in enumerate(fonts.findall(f"{NS}font")):
                    color = font.find(f"{NS}color")
                    if color is not None and (color.get("rgb") or "").upper() in BLUE_FONTS:
                        blue_fonts.add(index)
            xfs = styles.find(f"{NS}cellXfs")
            if xfs is not None:
                for index, xf in enumerate(xfs.findall(f"{NS}xf")):
                    if int(xf.get("fontId", "0")) in blue_fonts:
                        blue_styles.add(index)

        calc = workbook.find(f"{NS}calcPr")
        settings = {
            "full_calc_on_load": calc is not None and calc.get("fullCalcOnLoad") in ("1", "true"),
            "iterative_calc": calc is not None and calc.get("iterate") in ("1", "true"),
        }
        sheets: list[str] = []
        cells: dict[tuple[str, int, int], dict[str, Any]] = {}
        for sheet_el in workbook.iter(f"{NS}sheet"):
            name = sheet_el.get("name", "")
            target = rels.get(sheet_el.get(f"{NS_R}id"), "")
            part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            sheets.append(name)
            if part not in names:
                raise WorkbookError("MISSING_PART", f"sheet {name} points at missing {part}")
            root = _xml(_read(archive, part), part)
            shared: dict[str, tuple[str, int, int]] = {}
            for c in root.iter(f"{NS}c"):
                ref = c.get("r")
                if not ref:
                    raise WorkbookError("UNSUPPORTED_LAYOUT", f"cell without r= in {name}")
                row, column = _parse_cell(ref)
                ctype = c.get("t", "n")
                f_el = c.find(f"{NS}f")
                v_el = c.find(f"{NS}v")
                raw = v_el.text if v_el is not None else None
                formula = None
                formula_kind = None
                if f_el is not None:
                    formula_kind = f_el.get("t", "normal")
                    if formula_kind == "shared":
                        si = f_el.get("si", "")
                        if f_el.text:
                            shared[si] = (f_el.text, row, column)
                            formula = f_el.text
                        elif si in shared:
                            text, r0, c0 = shared[si]
                            formula = shift_formula(text, row - r0, column - c0)
                    else:
                        formula = f_el.text or ""
                if ctype == "s" and raw is not None:
                    value: Any = strings[int(raw)]
                elif ctype == "inlineStr":
                    is_el = c.find(f"{NS}is")
                    value = _text_of(is_el) if is_el is not None else ""
                elif ctype in ("str",):
                    value = raw or ""
                elif ctype == "b":
                    value = raw == "1"
                elif ctype == "e":
                    value = XLError(raw or "#N/A")
                elif raw is None:
                    value = None
                else:
                    value = float(raw)
                if formula is None and value is None:
                    continue
                cells[(name, row, column)] = {
                    "formula": formula,
                    "formula_kind": formula_kind,
                    "value": value,
                    "style": int(c.get("s", "0")),
                }
        external_parts = sorted(n for n in names if n.startswith("xl/externalLinks/"))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "sheets": sheets,
        "cells": cells,
        "settings": settings,
        "blue_styles": blue_styles,
        "external": sorted(set(external_rels)) + external_parts,
        "sha256": digest,
    }


# --------------------------------------------------------------------------
# Evaluation
# --------------------------------------------------------------------------

SUPPORTED_FUNCS = {"SUM", "MIN", "MAX", "AVERAGE", "ABS", "IF"}


def _to_number(value: Any) -> Any:
    if isinstance(value, XLError):
        return value
    if value is None:
        return 0.0
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return XLError("#VALUE!")


def _truthy(value: Any) -> Any:
    number = _to_number(value)
    if isinstance(number, XLError):
        return number
    return number != 0


def _compare(op: str, left: Any, right: Any) -> Any:
    def rank(value: Any) -> tuple[int, Any]:
        if value is None:
            return (0, 0.0)
        if isinstance(value, bool):
            return (2, value)
        if isinstance(value, (int, float)):
            return (0, float(value))
        return (1, str(value).lower())

    a, b = rank(left), rank(right)
    result = {
        "=": a == b,
        "<>": a != b,
        "<": a < b,
        ">": a > b,
        "<=": a <= b,
        ">=": a >= b,
    }[op]
    return result


class Evaluator:
    def __init__(self, cells: dict[tuple[str, int, int], dict[str, Any]], sheets: list[str]):
        self.cells = cells
        self.sheets = set(sheets)
        self.values: dict[tuple[str, int, int], Any] = {}

    def value_of(self, key: tuple[str, int, int]) -> Any:
        if key in self.values:
            return self.values[key]
        cell = self.cells.get(key)
        if cell is None:
            return None
        return cell["value"]

    def range_values(self, node: Any) -> list[Any]:
        _, sheet, r1, c1, r2, c2 = node
        if (r2 - r1 + 1) * (c2 - c1 + 1) > MAX_RANGE_CELLS:
            raise Unsupported("range too large")
        return [self.value_of((sheet, r, c)) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1)]

    def evaluate(self, node: Any) -> Any:
        kind = node[0]
        if kind in ("num", "str", "bool"):
            return node[1]
        if kind == "err":
            return XLError(node[1])
        if kind == "ref":
            if node[1] not in self.sheets:
                return XLError("#REF!")
            return self.value_of((node[1], node[2], node[3]))
        if kind == "range":
            raise Unsupported("range used outside a function")
        if kind in ("external", "name"):
            raise Unsupported(f"{kind} reference {node[1]}")
        if kind == "neg":
            value = _to_number(self.evaluate(node[1]))
            return value if isinstance(value, XLError) else -value
        if kind == "pct":
            value = _to_number(self.evaluate(node[1]))
            return value if isinstance(value, XLError) else value / 100
        if kind == "bin":
            return self.binary(node[1], self.evaluate(node[2]), self.evaluate(node[3]))
        if kind == "func":
            return self.function(node[1], node[2])
        raise Unsupported(f"node {kind}")

    def binary(self, op: str, left: Any, right: Any) -> Any:
        if isinstance(left, XLError):
            return left
        if isinstance(right, XLError):
            return right
        if op == "&":

            def text(value: Any) -> str:
                if value is None:
                    return ""
                if isinstance(value, bool):
                    return "TRUE" if value else "FALSE"
                if isinstance(value, float) and value.is_integer():
                    return str(int(value))
                return str(value)

            return text(left) + text(right)
        if op in ("=", "<>", "<", ">", "<=", ">="):
            return _compare(op, left, right)
        a, b = _to_number(left), _to_number(right)
        if isinstance(a, XLError):
            return a
        if isinstance(b, XLError):
            return b
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            return XLError("#DIV/0!") if b == 0 else a / b
        if op == "^":
            if a == 0 and b < 0:
                return XLError("#DIV/0!")
            if a < 0 and not float(b).is_integer():
                return XLError("#NUM!")
            try:
                result = a**b
            except OverflowError:
                return XLError("#NUM!")
            if isinstance(result, complex) or not math.isfinite(result):
                return XLError("#NUM!")
            return result
        raise Unsupported(f"operator {op}")

    def _numbers(self, args: list[Any]) -> Any:
        numbers: list[float] = []
        for arg in args:
            if arg[0] == "range":
                for value in self.range_values(arg):
                    if isinstance(value, XLError):
                        return value
                    if isinstance(value, (int, float)) and not isinstance(value, bool):
                        numbers.append(float(value))
            else:
                value = _to_number(self.evaluate(arg))
                if isinstance(value, XLError):
                    return value
                numbers.append(value)
        return numbers

    def function(self, name: str, args: list[Any]) -> Any:
        if name not in SUPPORTED_FUNCS:
            raise Unsupported(f"function {name}")
        if name == "IF":
            if not 1 <= len(args) <= 3:
                raise Unsupported("IF needs 1 to 3 arguments")
            condition = _truthy(self.evaluate(args[0]))
            if isinstance(condition, XLError):
                return condition
            if condition:
                return self.evaluate(args[1]) if len(args) > 1 else True
            return self.evaluate(args[2]) if len(args) > 2 else False
        numbers = self._numbers(args)
        if isinstance(numbers, XLError):
            return numbers
        if name == "SUM":
            return sum(numbers, 0.0)
        if name == "MIN":
            return min(numbers) if numbers else 0.0
        if name == "MAX":
            return max(numbers) if numbers else 0.0
        if name == "AVERAGE":
            return XLError("#DIV/0!") if not numbers else sum(numbers, 0.0) / len(numbers)
        if name == "ABS":
            if len(numbers) != 1:
                raise Unsupported("ABS needs one argument")
            return abs(numbers[0])
        raise Unsupported(f"function {name}")


def _same(cached: Any, computed: Any) -> bool:
    if isinstance(cached, XLError) or isinstance(computed, XLError):
        return cached == computed
    if isinstance(cached, bool) or isinstance(computed, bool):
        return cached == computed
    if isinstance(cached, (int, float)) and isinstance(computed, (int, float)):
        return math.isclose(cached, computed, rel_tol=REL_TOL, abs_tol=ABS_TOL)
    if cached is None:
        return False
    return str(cached) == str(computed)


def _jsonable(value: Any) -> Any:
    if isinstance(value, XLError):
        return value.code
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return int(value)
    return value


def _cycles(nodes: set[Any], deps: dict[Any, set[Any]]) -> list[list[Any]]:
    """Strongly connected components with more than one node, or a self-loop (Tarjan)."""
    index: dict[Any, int] = {}
    low: dict[Any, int] = {}
    on_stack: set[Any] = set()
    stack: list[Any] = []
    counter = 0
    result: list[list[Any]] = []
    for start in sorted(nodes):
        if start in index:
            continue
        work = [(start, iter(sorted(d for d in deps.get(start, ()) if d in nodes)))]
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted(d for d in deps.get(child, ()) if d in nodes))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                component = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    component.append(member)
                    if member == node:
                        break
                if len(component) > 1 or node in deps.get(node, ()):
                    result.append(sorted(component))
    return result


def recalculate(
    cells: dict[tuple[str, int, int], dict[str, Any]],
    sheets: list[str],
    asts: dict[Any, Any],
    order: list[Any],
    overrides: dict[Any, Any] | None = None,
) -> tuple[dict[Any, Any], dict[Any, str]]:
    evaluator = Evaluator(cells, sheets)
    for key, value in (overrides or {}).items():
        evaluator.values[key] = value
    unevaluable: dict[Any, str] = {}
    for key in order:
        try:
            evaluator.values[key] = evaluator.evaluate(asts[key])
        except Unsupported as exc:
            unevaluable[key] = str(exc)
            evaluator.values[key] = XLError("#UNSUPPORTED")
    return evaluator.values, unevaluable


def verify(
    path: Path,
    input_sheets: list[str],
    allowed_constants: list[float],
    perturbations: list[str],
    outputs_sheet: str,
) -> dict[str, Any]:
    book = read_workbook(path)
    cells = book["cells"]
    sheets = book["sheets"]
    sheet_set = set(sheets)
    findings: list[dict[str, Any]] = []

    def add(code: str, key: Any, detail: str) -> None:
        findings.append({"code": code, "cell": cell_name(*key) if key else None, "detail": detail})

    def label(key: tuple[str, int, int]) -> str | None:
        text = cells.get((key[0], key[1], 1), {}).get("value")
        return text if isinstance(text, str) else None

    for missing in [s for s in input_sheets if s not in sheet_set]:
        raise WorkbookError("BAD_ARGUMENT", f"input sheet {missing!r} is not in the workbook")
    if book["settings"]["iterative_calc"]:
        add(
            "ITERATIVE_CALCULATION_ENABLED",
            None,
            "calcPr iterate=1 lets circular references settle silently",
        )
    for target in book["external"]:
        add("EXTERNAL_LINK", None, f"workbook links outside itself: {target}")

    asts: dict[Any, Any] = {}
    deps: dict[Any, set[Any]] = {}
    input_cells = []
    flagged: set[Any] = set()
    for key, cell in sorted(cells.items()):
        sheet = key[0]
        if cell["formula"] is None:
            numeric = isinstance(cell["value"], (int, float)) and not isinstance(cell["value"], bool)
            if numeric and sheet in input_sheets:
                input_cells.append(
                    {
                        "cell": cell_name(*key),
                        "label": label(key),
                        "value": _jsonable(cell["value"]),
                        "input_style": cell["style"] in book["blue_styles"],
                    }
                )
            elif numeric:
                add(
                    "HARDCODED_CONSTANT",
                    key,
                    f"number {_jsonable(cell['value'])} typed on a calculation sheet (row label: {label(key)!r})",
                )
            continue
        if cell["formula_kind"] == "dataTable":
            add("UNEVALUABLE_FORMULA", key, "Excel data table (What-If) is not plain formulas")
            continue
        try:
            ast = Parser(cell["formula"], sheet).parse()
        except Unsupported as exc:
            add("UNEVALUABLE_FORMULA", key, f"{exc}: ={cell['formula']}")
            continue
        asts[key] = ast
        refs: set[Any] = set()
        literals = []
        for node in walk(ast):
            kind = node[0]
            if kind == "num" and not any(math.isclose(node[1], allowed) for allowed in allowed_constants):
                literals.append(_jsonable(node[1]))
            elif kind == "err" and node[1] == "#REF!":
                add("BROKEN_REFERENCE", key, f"#REF! in ={cell['formula']}")
            elif kind == "external":
                add("EXTERNAL_LINK", key, f"external reference {node[1]}")
            elif kind == "name":
                add("UNEVALUABLE_FORMULA", key, f"defined name {node[1]} is not resolved")
                flagged.add(key)
            elif kind == "func" and node[1] not in SUPPORTED_FUNCS:
                add("UNEVALUABLE_FORMULA", key, f"function {node[1]} is outside the subset")
                flagged.add(key)
            elif kind in ("ref", "range"):
                if node[1] not in sheet_set:
                    add("MISSING_SHEET_REFERENCE", key, f"sheet {node[1]!r} does not exist")
                    continue
                if kind == "ref":
                    refs.add((node[1], node[2], node[3]))
                else:
                    _, s, r1, c1, r2, c2 = node
                    if (r2 - r1 + 1) * (c2 - c1 + 1) > MAX_RANGE_CELLS:
                        add("UNEVALUABLE_FORMULA", key, "range too large to evaluate")
                        continue
                    refs.update((s, r, c) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1))
        if literals:
            add(
                "LITERAL_IN_FORMULA",
                key,
                f"literal number(s) {literals} inside ={cell['formula']}; move them to an input cell",
            )
        deps[key] = refs

    formula_keys = set(asts)
    cycles = _cycles(formula_keys, deps)
    for component in cycles:
        names = [cell_name(*k) for k in component]
        shown = ", ".join(names[:12]) + (" ..." if len(names) > 12 else "")
        add("CIRCULAR_REFERENCE", component[0], f"{len(names)} cells form a cycle: {shown}")

    report: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "workbook": str(path),
        "sha256": book["sha256"],
        "sheets": sheets,
        "input_sheets": input_sheets,
        "workbook_settings": book["settings"],
        "summary": {
            "formula_cells": len([c for c in cells.values() if c["formula"] is not None]),
            "input_cells": len(input_cells),
            "input_cells_with_input_style": sum(1 for c in input_cells if c["input_style"]),
        },
        "inputs": input_cells,
        "findings": findings,
        "recalculation": None,
        "perturbation": None,
    }

    if cycles:
        report["recalculation"] = {"status": "NOT_RUN", "reason": "circular references"}
    else:
        order = _topological(formula_keys, deps)
        values, unevaluable = recalculate(cells, sheets, asts, order)
        for key, reason in sorted(unevaluable.items()):
            if key not in flagged:
                add("UNEVALUABLE_FORMULA", key, reason)
        compared = mismatched = missing = 0
        max_diff = 0.0
        for key in order:
            if key in unevaluable:
                continue
            cached = cells[key]["value"]
            computed = values[key]
            if cached is None:
                missing += 1
                continue
            compared += 1
            if isinstance(cached, (int, float)) and isinstance(computed, (int, float)):
                if not isinstance(cached, bool) and not isinstance(computed, bool):
                    max_diff = max(max_diff, abs(cached - computed))
            if not _same(cached, computed):
                mismatched += 1
                add(
                    "CACHED_VALUE_MISMATCH",
                    key,
                    f"file shows {_jsonable(cached)!r}, formulas give {_jsonable(computed)!r}",
                )
        report["recalculation"] = {
            "status": "MATCH" if not mismatched and not unevaluable else "MISMATCH",
            "evaluated": len(order) - len(unevaluable),
            "compared_with_cache": compared,
            "no_cached_value": missing,
            "mismatches": mismatched,
            "unevaluable": len(unevaluable),
            "max_abs_difference": max_diff,
        }
        if perturbations:
            report["perturbation"] = perturb(cells, sheets, asts, order, values, perturbations, outputs_sheet, label)

    report["findings"] = sorted(findings, key=lambda f: (f["code"], f["cell"] or ""))
    report["summary"]["findings"] = len(findings)
    report["summary"]["findings_by_code"] = _count(f["code"] for f in findings)
    report["status"] = "LINKED" if not findings else "FINDINGS"
    return report


def _count(items) -> dict[str, int]:
    out: dict[str, int] = {}
    for item in items:
        out[item] = out.get(item, 0) + 1
    return dict(sorted(out.items()))


def _topological(nodes: set[Any], deps: dict[Any, set[Any]]) -> list[Any]:
    pending = {n: {d for d in deps.get(n, ()) if d in nodes} for n in nodes}
    users: dict[Any, list[Any]] = {}
    for node, ds in pending.items():
        for d in ds:
            users.setdefault(d, []).append(node)
    ready = sorted(n for n, ds in pending.items() if not ds)
    order: list[Any] = []
    while ready:
        node = ready.pop()
        order.append(node)
        for user in users.get(node, ()):
            pending[user].discard(node)
            if not pending[user]:
                ready.append(user)
    return order


PERTURB_RE = re.compile(r"^(?P<ref>.+?!\$?[A-Za-z]{1,3}\$?\d+)=(?P<op>[-+*]?)(?P<num>.+)$")


def _parse_perturb(text: str, sheets: list[str]) -> tuple[tuple[str, int, int], str, float]:
    match = PERTURB_RE.match(text.strip())
    if not match:
        raise WorkbookError(
            "BAD_ARGUMENT",
            f"--perturb {text!r}: use SHEET!CELL=+N, =-N, =*N or =N",
        )
    try:
        amount = float(match.group("num"))
    except ValueError as exc:
        raise WorkbookError("BAD_ARGUMENT", f"--perturb {text!r}: bad number") from exc
    sheet_part, cell_part = match.group("ref").rsplit("!", 1)
    sheet = _unquote_sheet(sheet_part, "") if sheet_part.startswith("'") else sheet_part
    if sheet not in sheets:
        raise WorkbookError("BAD_ARGUMENT", f"--perturb sheet {sheet!r} not in workbook")
    row, column = _parse_cell(cell_part)
    return (sheet, row, column), match.group("op") or "=", amount


def perturb(cells, sheets, asts, order, baseline, specs, outputs_sheet, label) -> dict[str, Any]:
    overrides: dict[Any, Any] = {}
    changes = []
    for spec in specs:
        key, op, amount = _parse_perturb(spec, sheets)
        cell = cells.get(key)
        if cell is None or cell["formula"] is not None or not isinstance(cell["value"], (int, float)):
            raise WorkbookError("BAD_ARGUMENT", f"--perturb {spec!r}: target is not a numeric input cell")
        before = float(cell["value"])
        after = {"+": before + amount, "-": before - amount, "*": before * amount, "=": amount}[op]
        overrides[key] = after
        changes.append({"cell": cell_name(*key), "label": label(key), "before": before, "after": after})
    values, _ = recalculate(cells, sheets, asts, order, overrides)
    changed = [k for k in order if not _same(baseline[k], values[k])]
    outputs = []
    unchanged = 0
    for key in order:
        if key[0] != outputs_sheet:
            continue
        if key in changed:
            before, after = baseline[key], values[key]
            entry = {
                "cell": cell_name(*key),
                "label": label(key),
                "before": _jsonable(before),
                "after": _jsonable(after),
            }
            if isinstance(before, float) and isinstance(after, float):
                entry["delta"] = after - before
            outputs.append(entry)
        else:
            unchanged += 1
    outputs.sort(key=lambda e: _row_of(e["cell"]))
    return {
        "changes": changes,
        "changed_cells": len(changed),
        "changed_by_sheet": _count(k[0] for k in changed),
        "outputs_sheet": outputs_sheet,
        "changed_outputs": outputs,
        "unchanged_outputs": unchanged,
    }


def _row_of(name: str) -> int:
    return int(re.search(r"(\d+)$", name).group(1))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("workbook", type=Path)
    parser.add_argument(
        "--input-sheet",
        action="append",
        help="sheet whose typed numbers are inputs (repeatable; default Assumptions)",
    )
    parser.add_argument(
        "--allow-constant",
        action="append",
        type=float,
        default=[],
        help="extra literal allowed inside formulas (repeatable; 0 and 1 always allowed)",
    )
    parser.add_argument(
        "--perturb",
        action="append",
        default=[],
        help='change an input and report what moves, e.g. "Assumptions!E12=+1"',
    )
    parser.add_argument("--outputs-sheet", default="Returns")
    parser.add_argument("--output", type=Path, help="write the JSON report here")
    args = parser.parse_args(argv)
    try:
        report = verify(
            args.workbook,
            args.input_sheet or ["Assumptions"],
            list(DEFAULT_ALLOWED_CONSTANTS) + args.allow_constant,
            args.perturb,
            args.outputs_sheet,
        )
    except WorkbookError as exc:
        print(
            json.dumps(
                {
                    "schema_version": SCHEMA_VERSION,
                    "status": "ERROR",
                    "error": {"code": exc.code, "message": str(exc)},
                },
                indent=2,
            )
        )
        return 2
    text = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0 if report["status"] == "LINKED" else 1


if __name__ == "__main__":
    sys.exit(main())
