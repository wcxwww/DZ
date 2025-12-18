#!/usr/bin/env python3
"""
Инструмент командной строки для учебного конфигурационного языка.
Преобразует текст из входного формата в XML.
"""

import sys
import re
import argparse
from pathlib import Path
from xml.etree.ElementTree import Element, tostring
from xml.dom import minidom
from enum import Enum
from typing import List, Dict, Optional, Any

# ========== Ошибки ==========
class ConfigError(Exception):
    def __init__(self, message: str, line: int = -1, column: int = -1):
        if line != -1:
            message = f"Строка {line}, колонка {column}: {message}"
        super().__init__(message)
        self.line = line
        self.column = column

# ========== Лексический анализатор ==========
class TokenType(Enum):
    LIST = 'LIST'
    ASSIGN = 'ASSIGN'
    CONST_REF = 'CONST_REF'
    NUMBER = 'NUMBER'
    NAME = 'NAME'
    STRING = 'STRING'
    BOOLEAN = 'BOOLEAN'
    LPAREN = 'LPAREN'
    RPAREN = 'RPAREN'
    LBRACKET = 'LBRACKET'
    RBRACKET = 'RBRACKET'
    EOF = 'EOF'

class Token:
    def __init__(self, type: TokenType, value: str, line: int, column: int):
        self.type = type
        self.value = value
        self.line = line
        self.column = column
    
    def __repr__(self):
        return f'Token({self.type}, {repr(self.value)}, {self.line}, {self.column})'

class Lexer:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens = []
        
        # Регулярные выражения для токенов (в порядке приоритета)
        self.patterns = [
            (r'//.*', None),  # Однострочный комментарий
            (r'\{\{!.*?\}\}', None, re.DOTALL),  # Многострочный комментарий
            (r'\s+', None),  # Пробелы
            (r'0[oO][0-7]+', TokenType.NUMBER),  # Восьмеричные числа
            (r'true|false', TokenType.BOOLEAN),  # Булевы значения
            (r'"[^"]*"', TokenType.STRING),  # Строки в двойных кавычках
            (r"'[^']*'", TokenType.STRING),  # Строки в одинарных кавычках
            (r'list', TokenType.LIST),  # Ключевое слово list
            (r'=', TokenType.ASSIGN),  # Оператор присваивания
            (r'\?\[', TokenType.CONST_REF),  # Ссылка на константу
            (r'\(', TokenType.LPAREN),  # Левая круглая скобка
            (r'\)', TokenType.RPAREN),  # Правая круглая скобка
            (r'\[', TokenType.LBRACKET),  # Левая квадратная скобка
            (r'\]', TokenType.RBRACKET),  # Правая квадратная скобка
            (r'[_a-z]+', TokenType.NAME),  # Имена (только строчные буквы и _)
        ]
    
    def tokenize(self) -> List[Token]:
        """Разбивает текст на токены."""
        while self.pos < len(self.text):
            match = None
            
            for pattern_info in self.patterns:
                if len(pattern_info) == 3:
                    pattern, token_type, flags = pattern_info
                    regex = re.compile(pattern, flags)
                else:
                    pattern, token_type = pattern_info
                    regex = re.compile(pattern)
                
                regex_match = regex.match(self.text, self.pos)
                if regex_match:
                    match = regex_match
                    if token_type:  # Не None (не комментарий и не пробелы)
                        value = match.group(0)
                        token = Token(token_type, value, self.line, self.column)
                        self.tokens.append(token)
                    
                    # Обновляем позицию
                    text = match.group(0)
                    lines = text.count('\n')
                    if lines > 0:
                        self.line += lines
                        self.column = len(text.split('\n')[-1]) + 1
                    else:
                        self.column += len(text)
                    
                    self.pos = match.end()
                    break
            
            if not match:
                # Неизвестный символ
                raise ConfigError(
                    f"Неизвестный символ '{self.text[self.pos]}'",
                    self.line,
                    self.column
                )
        
        # Добавляем токен конца файла
        self.tokens.append(Token(TokenType.EOF, '', self.line, self.column))
        return self.tokens

# ========== Синтаксический анализатор ==========
class ASTNode:
    """Базовый класс для узлов AST."""
    pass

class NumberNode(ASTNode):
    def __init__(self, value: str):
        self.value = value
        try:
            self.decimal_value = int(value, 8)  # Конвертируем из восьмеричной
        except ValueError:
            raise ConfigError(f"Некорректное восьмеричное число: {value}")
    
    def __repr__(self):
        return f'Number({self.value})'

class StringNode(ASTNode):
    def __init__(self, value: str):
        self.value = value[1:-1]  # Убираем кавычки
    
    def __repr__(self):
        return f'String({repr(self.value)})'

class BooleanNode(ASTNode):
    def __init__(self, value: str):
        self.value = value.lower() == 'true'
    
    def __repr__(self):
        return f'Boolean({self.value})'

class NameNode(ASTNode):
    def __init__(self, name: str):
        self.name = name
    
    def __repr__(self):
        return f'Name({self.name})'

class ListNode(ASTNode):
    def __init__(self, elements: List[ASTNode]):
        self.elements = elements
    
    def __repr__(self):
        return f'List({self.elements})'

class AssignmentNode(ASTNode):
    def __init__(self, name: NameNode, value: ASTNode):
        self.name = name
        self.value = value
    
    def __repr__(self):
        return f'Assignment({self.name} = {self.value})'

class ConstRefNode(ASTNode):
    def __init__(self, name: NameNode):
        self.name = name
    
    def __repr__(self):
        return f'ConstRef({self.name})'

class Parser:
    def __init__(self, text: str):
        self.lexer = Lexer(text)
        self.tokens = []
        self.current_token = None
        self.pos = 0
        self.constants: Dict[str, ASTNode] = {}
    
    def parse(self) -> List[ASTNode]:
        """Парсит весь файл и возвращает список AST-узлов."""
        self.tokens = self.lexer.tokenize()
        self.pos = 0
        self.current_token = self.tokens[0]
        
        statements = []
        while self.current_token.type != TokenType.EOF:
            statements.append(self.parse_statement())
        
        # Разрешаем ссылки на константы
        resolved_statements = []
        for stmt in statements:
            resolved_statements.append(self.resolve_constants(stmt))
        
        return resolved_statements
    
    def advance(self):
        """Переходит к следующему токену."""
        self.pos += 1
        if self.pos < len(self.tokens):
            self.current_token = self.tokens[self.pos]
        else:
            self.current_token = Token(TokenType.EOF, '', -1, -1)
    
    def expect(self, token_type: TokenType, error_msg: str = None):
        """Проверяет, что текущий токен имеет ожидаемый тип."""
        if self.current_token.type == token_type:
            token = self.current_token
            self.advance()
            return token
        
        if not error_msg:
            error_msg = f"Ожидался {token_type}, получен {self.current_token.type}"
        raise ConfigError(error_msg, self.current_token.line, self.current_token.column)
    
    def parse_statement(self) -> ASTNode:
        """Парсит оператор (присваивание или значение)."""
        if self.current_token.type == TokenType.NAME:
            # Может быть присваиванием или значением
            name_token = self.current_token
            self.advance()
            
            if self.current_token.type == TokenType.ASSIGN:
                self.advance()  # Пропускаем '='
                value = self.parse_value()
                node = AssignmentNode(NameNode(name_token.value), value)
                # Сохраняем константу для последующего разрешения
                self.constants[name_token.value] = value
                return node
            else:
                # Это имя используется как значение
                self.pos -= 1  # Возвращаемся назад
                self.current_token = name_token
                return self.parse_value()
        else:
            return self.parse_value()
    
    def parse_value(self) -> ASTNode:
        """Парсит значение (число, строка, булево, массив, ссылка на константу)."""
        if self.current_token.type == TokenType.NUMBER:
            token = self.current_token
            self.advance()
            return NumberNode(token.value)
        
        elif self.current_token.type == TokenType.STRING:
            token = self.current_token
            self.advance()
            return StringNode(token.value)
        
        elif self.current_token.type == TokenType.BOOLEAN:
            token = self.current_token
            self.advance()
            return BooleanNode(token.value)
        
        elif self.current_token.type == TokenType.NAME:
            token = self.current_token
            self.advance()
            return NameNode(token.value)
        
        elif self.current_token.type == TokenType.CONST_REF:
            self.advance()  # Пропускаем '?['
            self.expect(TokenType.LBRACKET, "Ожидалась '[' после '?'")
            
            if self.current_token.type != TokenType.NAME:
                raise ConfigError("Ожидалось имя константы", 
                                self.current_token.line, 
                                self.current_token.column)
            
            name_token = self.current_token
            self.advance()
            
            self.expect(TokenType.RBRACKET, "Ожидалась ']'")
            return ConstRefNode(NameNode(name_token.value))
        
        elif self.current_token.type == TokenType.LPAREN:
            return self.parse_list()
        
        else:
            raise ConfigError(
                f"Неожиданный токен {self.current_token.type}",
                self.current_token.line,
                self.current_token.column
            )
    
    def parse_list(self) -> ListNode:
        """Парсит массив."""
        self.expect(TokenType.LPAREN, "Ожидалась '('")
        self.expect(TokenType.LIST, "Ожидалось ключевое слово 'list'")
        
        elements = []
        while (self.current_token.type != TokenType.RPAREN and 
               self.current_token.type != TokenType.EOF):
            elements.append(self.parse_value())
        
        self.expect(TokenType.RPAREN, "Ожидалась ')'")
        return ListNode(elements)
    
    def resolve_constants(self, node: ASTNode) -> ASTNode:
        """Разрешает ссылки на константы в AST."""
        if isinstance(node, ConstRefNode):
            const_name = node.name.name
            if const_name not in self.constants:
                raise ConfigError(f"Неопределенная константа '{const_name}'")
            return self.resolve_constants(self.constants[const_name])
        
        elif isinstance(node, ListNode):
            resolved_elements = [self.resolve_constants(elem) for elem in node.elements]
            return ListNode(resolved_elements)
        
        elif isinstance(node, AssignmentNode):
            resolved_value = self.resolve_constants(node.value)
            return AssignmentNode(node.name, resolved_value)
        
        else:
            return node

# ========== Трансформер в XML ==========
class XMLTransformer:
    def __init__(self):
        pass
    
    def transform(self, ast_nodes: List[ASTNode]) -> str:
        """Преобразует AST в XML строку."""
        root = Element('config')
        
        for node in ast_nodes:
            if isinstance(node, AssignmentNode):
                const_elem = Element('constant')
                const_elem.set('name', node.name.name)
                const_elem.append(self._transform_value(node.value))
                root.append(const_elem)
            else:
                value_elem = self._transform_value(node)
                root.append(value_elem)
        
        # Форматируем XML
        xml_str = tostring(root, encoding='unicode')
        dom = minidom.parseString(xml_str)
        return dom.toprettyxml(indent='  ')
    
    def _transform_value(self, node: ASTNode) -> Element:
        """Преобразует значение в XML элемент."""
        if isinstance(node, NumberNode):
            elem = Element('number')
            elem.set('octal', node.value)
            elem.text = str(node.decimal_value)
            return elem
        
        elif isinstance(node, StringNode):
            elem = Element('string')
            elem.text = node.value
            return elem
        
        elif isinstance(node, BooleanNode):
            elem = Element('boolean')
            elem.text = str(node.value).lower()
            return elem
        
        elif isinstance(node, NameNode):
            elem = Element('name')
            elem.text = node.name
            return elem
        
        elif isinstance(node, ListNode):
            elem = Element('list')
            for child in node.elements:
                child_elem = self._transform_value(child)
                value_elem = Element('value')
                value_elem.append(child_elem)
                elem.append(value_elem)
            return elem
        
        elif isinstance(node, ConstRefNode):
            elem = Element('const_ref')
            name_elem = Element('name')
            name_elem.text = node.name.name
            elem.append(name_elem)
            return elem
        
        else:
            elem = Element('unknown')
            elem.text = str(node)
            return elem

# ========== Командный интерфейс ==========
def main():
    parser = argparse.ArgumentParser(
        description='Преобразователь учебного конфигурационного языка в XML'
    )
    parser.add_argument(
        '-i', '--input',
        required=True,
        help='Путь к входному файлу'
    )
    parser.add_argument(
        '-o', '--output',
        type=argparse.FileType('w'),
        default=sys.stdout,
        help='Путь к выходному файлу (по умолчанию stdout)'
    )
    
    args = parser.parse_args()
    
    try:
        # Чтение входного файла
        input_path = Path(args.input)
        if not input_path.exists():
            print(f"Ошибка: файл {args.input} не найден", file=sys.stderr)
            sys.exit(1)
        
        content = input_path.read_text(encoding='utf-8')
        
        # Парсинг и преобразование
        config_parser = Parser(content)
        ast = config_parser.parse()
        
        transformer = XMLTransformer()
        xml_output = transformer.transform(ast)
        
        # Запись результата
        args.output.write(xml_output)
        
    except ConfigError as e:
        print(f"Ошибка конфигурации: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Неожиданная ошибка: {e}", file=sys.stderr)
        sys.exit(2)

if __name__ == '__main__':
    main()