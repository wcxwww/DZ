#!/usr/bin/env python3
"""
Тесты для инструмента конфигурационного языка.
"""

import pytest
import tempfile
import subprocess
import sys
from pathlib import Path
from config2xml import Lexer, Parser, XMLTransformer, ConfigError, TokenType

# ========== Тесты лексического анализатора ==========
def test_lexer_numbers():
    lexer = Lexer('0o123 0O777')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.NUMBER
    assert tokens[0].value == '0o123'
    assert tokens[1].type == TokenType.NUMBER
    assert tokens[1].value == '0O777'

def test_lexer_names():
    lexer = Lexer('my_var _another_var')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.NAME
    assert tokens[0].value == 'my_var'
    assert tokens[1].type == TokenType.NAME
    assert tokens[1].value == '_another_var'

def test_lexer_comments():
    lexer = Lexer('var = 0o10 // комментарий\nvalue')
    tokens = lexer.tokenize()
    
    assert len(tokens) == 5  # var, =, 0o10, value, EOF
    assert tokens[0].value == 'var'
    assert tokens[1].type == TokenType.ASSIGN
    assert tokens[2].value == '0o10'
    assert tokens[3].value == 'value'

def test_lexer_multiline_comments():
    lexer = Lexer('''var = 0o10
{{! многострочный
комментарий !}}
value''')
    tokens = lexer.tokenize()
    
    assert tokens[0].value == 'var'
    assert tokens[1].type == TokenType.ASSIGN
    assert tokens[2].value == '0o10'
    assert tokens[3].value == 'value'

def test_lexer_const_ref():
    lexer = Lexer('?[my_const]')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.CONST_REF
    assert tokens[1].type == TokenType.LBRACKET
    assert tokens[2].type == TokenType.NAME
    assert tokens[3].type == TokenType.RBRACKET

def test_lexer_list():
    lexer = Lexer('(list 0o1 0o2 0o3)')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.LPAREN
    assert tokens[1].type == TokenType.LIST
    assert tokens[2].type == TokenType.NUMBER
    assert tokens[3].type == TokenType.NUMBER
    assert tokens[4].type == TokenType.NUMBER
    assert tokens[5].type == TokenType.RPAREN

def test_lexer_strings():
    lexer = Lexer('"hello" \'world\'')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.STRING
    assert tokens[0].value == '"hello"'
    assert tokens[1].type == TokenType.STRING
    assert tokens[1].value == "'world'"

def test_lexer_boolean():
    lexer = Lexer('true false')
    tokens = lexer.tokenize()
    
    assert tokens[0].type == TokenType.BOOLEAN
    assert tokens[0].value == 'true'
    assert tokens[1].type == TokenType.BOOLEAN
    assert tokens[1].value == 'false'

def test_lexer_error():
    lexer = Lexer('var = @invalid')
    with pytest.raises(ConfigError) as exc_info:
        lexer.tokenize()
    assert "Неизвестный символ" in str(exc_info.value)

# ========== Тесты парсера ==========
def test_parser_simple_assignment():
    parser = Parser('port = 0o7777')
    ast = parser.parse()
    
    assert len(ast) == 1
    assert ast[0].name.name == 'port'
    assert ast[0].value.value == '0o7777'
    assert ast[0].value.decimal_value == 4095  # 0o7777 = 4095

def test_parser_list_assignment():
    parser = Parser('ips = (list 0o127 0o0 0o0 0o1)')
    ast = parser.parse()
    
    assert len(ast) == 1
    assert ast[0].name.name == 'ips'
    assert len(ast[0].value.elements) == 4
    assert ast[0].value.elements[0].decimal_value == 87  # 0o127 = 87
    assert ast[0].value.elements[3].decimal_value == 1   # 0o1 = 1

def test_parser_const_ref():
    parser = Parser('port = 0o8080\nconfig = ?[port]')
    ast = parser.parse()
    
    assert len(ast) == 2
    # После разрешения констант, config должен содержать число 0o8080
    assert ast[1].value.decimal_value == 4104  # 0o8080 = 4104

def test_parser_nested_list():
    parser = Parser('matrix = (list (list 0o1 0o2) (list 0o3 0o4))')
    ast = parser.parse()
    
    outer_list = ast[0].value
    assert len(outer_list.elements) == 2
    assert len(outer_list.elements[0].elements) == 2
    assert len(outer_list.elements[1].elements) == 2
    assert outer_list.elements[0].elements[0].decimal_value == 1
    assert outer_list.elements[1].elements[1].decimal_value == 4

def test_parser_string_values():
    parser = Parser('name = "server1"\nenabled = true')
    ast = parser.parse()
    
    assert len(ast) == 2
    assert ast[0].name.name == 'name'
    assert ast[0].value.value == 'server1'
    assert ast[1].name.name == 'enabled'
    assert ast[1].value.value == True

def test_parser_error_missing_bracket():
    parser = Parser('arr = (list 0o1 0o2')
    with pytest.raises(ConfigError):
        parser.parse()

def test_parser_error_undefined_const():
    parser = Parser('value = ?[undefined]')
    with pytest.raises(ConfigError) as exc_info:
        parser.parse()
    assert "Неопределенная константа" in str(exc_info.value)

def test_parser_error_invalid_number():
    parser = Parser('num = 0o89')
    with pytest.raises(ConfigError) as exc_info:
        parser.parse()
    assert "Некорректное восьмеричное число" in str(exc_info.value)

# ========== Тесты трансформера ==========
def test_transformer_simple():
    parser = Parser('port = 0o20')
    ast = parser.parse()
    
    transformer = XMLTransformer()
    xml = transformer.transform(ast)
    
    assert '<config>' in xml
    assert '<constant name="port">' in xml
    assert '<number octal="0o20">16</number>' in xml  # 0o20 = 16

def test_transformer_list():
    parser = Parser('arr = (list 0o1 0o2 0o3)')
    ast = parser.parse()
    
    transformer = XMLTransformer()
    xml = transformer.transform(ast)
    
    assert '<list>' in xml
    assert '<value>' in xml
    assert '<number octal="0o1">1</number>' in xml
    assert xml.count('<value>') == 3

def test_transformer_multiple():
    parser = Parser('''a = 0o10
b = "test"
c = true''')
    ast = parser.parse()
    
    transformer = XMLTransformer()
    xml = transformer.transform(ast)
    
    assert xml.count('<constant ') == 3
    assert '<string>test</string>' in xml
    assert '<boolean>true</boolean>' in xml

def test_transformer_const_ref():
    parser = Parser('''base = 0o100
value = ?[base]''')
    ast = parser.parse()
    
    transformer = XMLTransformer()
    xml = transformer.transform(ast)
    
    # После разрешения констант, ?[base] заменяется на число
    assert '<number octal="0o100">64</number>' in xml
    assert xml.count('<number octal="0o100">64</number>') == 2

# ========== Интеграционные тесты ==========
def test_cli_basic():
    """Тестирование работы через командную строку."""
    config_content = '''// Пример конфигурации
port = 0o7777
hosts = (list 0o127 0o0 0o0 0o1)'''
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.conf', delete=False) as f:
        f.write(config_content)
        config_path = f.name
    
    try:
        result = subprocess.run(
            [sys.executable, 'config2xml.py', '-i', config_path],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        assert result.returncode == 0
        assert '<config>' in result.stdout
        assert '<constant name="port">' in result.stdout
        assert '<list>' in result.stdout
        assert '<number octal="0o7777">4095</number>' in result.stdout
    finally:
        Path(config_path).unlink()

def test_cli_with_output_file():
    config_content = 'test = 0o10'
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.conf', delete=False) as f:
        f.write(config_content)
        config_path = f.name
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.xml', delete=False) as out:
        out_path = out.name
    
    try:
        result = subprocess.run(
            [sys.executable, 'config2xml.py', '-i', config_path, '-o', out_path],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        assert result.returncode == 0
        with open(out_path, 'r') as f:
            output = f.read()
            assert '<config>' in output
            assert '<constant name="test">' in output
    finally:
        Path(config_path).unlink()
        Path(out_path).unlink()

def test_cli_error_nonexistent_file():
    result = subprocess.run(
        [sys.executable, 'config2xml.py', '-i', 'nonexistent.conf'],
        capture_output=True,
        text=True,
        timeout=5
    )
    
    assert result.returncode == 1
    assert 'не найден' in result.stderr.lower()

def test_cli_syntax_error():
    config_content = 'port = 0o89'  # Некорректное число
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.conf', delete=False) as f:
        f.write(config_content)
        config_path = f.name
    
    try:
        result = subprocess.run(
            [sys.executable, 'config2xml.py', '-i', config_path],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        assert result.returncode == 1
        assert 'ошибка' in result.stderr.lower()
    finally:
        Path(config_path).unlink()

# ========== Запуск всех тестов ==========
if __name__ == '__main__':
    pytest.main([__file__, '-v'])