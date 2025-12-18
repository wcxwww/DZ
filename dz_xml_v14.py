#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#Вариант 14
import argparse
import sys
from typing import Any, Dict, List, Tuple

import lark
from xml.etree import ElementTree as ET

#Грамматика Lark

grammar = r"""
start: statement*

statement: NAME "=" value          -> const_decl

?value: number
      | array
      | const_ref

number: NUM

array: "(" "list" value+ ")"

const_ref: "?[" NAME "]"

NUM: /0[oO][0-7]+/
NAME: /[a-z_][a-z_0-9]*/

SL_COMMENT: /\/\/[^\n]*/
MLCOMMENT: "{{!" /(.|\n)*?/ "}}"

%ignore SL_COMMENT
%ignore MLCOMMENT
%ignore /[ \t\r\n]+/
"""


class BuildAST(lark.Transformer):

    def const_decl(self, items):
        name, value = items
        return (str(name), value)

    def start(self, items):
        return items

    def number(self, items):
        (tok,) = items
        return ("num", str(tok))

    def array(self, items):
        # items — value_ast
        return ("array", items)

    def const_ref(self, items):
        (name,) = items
        return ("ref", str(name))



def eval_config(ast: List[Tuple[str, Any]]) -> Dict[str, Any]:
    env: Dict[str, Any] = {}
    result: Dict[str, Any] = {}

    def eval_value(node: Any) -> Any:
        kind = node[0]

        if kind == "num":
            token_str = node[1]
            return int(token_str[2:], 8)

        if kind == "array":
            return [eval_value(v) for v in node[1]]

        if kind == "ref":
            name = node[1]
            if name not in env:
                raise ValueError(f"Unknown constant: {name}")
            return env[name]

        raise ValueError(f"Invalid AST node: {node!r}")

    for name, value_ast in ast:
        value = eval_value(value_ast)
        env[name] = value
        result[name] = value

    return result



def build_xml(data: Dict[str, Any]) -> ET.Element:
    root = ET.Element("config")

    def emit_array(parent: ET.Element, arr: List[Any]):
        for v in arr:
            if isinstance(v, list):
                el = ET.SubElement(parent, "array")
                emit_array(el, v)
            else:
                el = ET.SubElement(parent, "number")
                el.text = str(v)

    def emit_value(parent: ET.Element, name: str, value: Any):
        if isinstance(value, list):
            el = ET.SubElement(parent, "array", name=name)
            emit_array(el, value)
        else:
            el = ET.SubElement(parent, "number", name=name)
            el.text = str(value)

    for name, val in data.items():
        emit_value(root, name, val)

    return root


parser = lark.Lark(grammar, parser="lalr")


def main(argv: List[str] | None = None) -> None:
    argp = argparse.ArgumentParser(
        description="Транслятор учебного конфигурационного языка (массивы list, ?[name]) в XML"
    )
    argp.add_argument(
        "-i",
        "--input",
        required=True,
        help="Путь к входному файлу с конфигурацией",
    )
    args = argp.parse_args(argv)

    try:
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print(f"Cannot open input file: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        tree = parser.parse(text)
    except lark.LarkError as e:
        print(f"Syntax error: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        ast = BuildAST().transform(tree)
        data = eval_config(ast)
    except Exception as e:
        print(f"Semantic error: {e}", file=sys.stderr)
        sys.exit(1)

    root = build_xml(data)
    xml_str = ET.tostring(root, encoding="unicode")
    print(xml_str)


if __name__ == "__main__":
    main()
