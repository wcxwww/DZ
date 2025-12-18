#!/usr/bin/env python3
"""
Примеры конфигураций для учебного конфигурационного языка.
"""

WEB_SERVER_CONFIG = '''// Конфигурация веб-сервера
server_name = "my_web_server"
port = 0o7777
workers = 0o4
debug = false

// Список разрешенных хостов
allowed_hosts = (list 
    "127.0.0.1" 
    "192.168.1.1" 
    "10.0.0.1"
)

// Настройки SSL
ssl_settings = (list
    (list "cert_path" "/etc/ssl/cert.pem")
    (list "key_path" "/etc/ssl/key.pem")
    (list "enabled" true)
)

// Параметры логирования
log_level = "INFO"
log_files = (list
    "/var/log/access.log"
    "/var/log/error.log"
)

// Использование констант
default_port = 0o8080
current_port = ?[default_port]
'''

GAME_CONFIG = '''// Конфигурация игрового движка
game_title = "Epic Adventure"

// Настройки графики
graphics = (list
    (list "resolution_width" 0o1440)
    (list "resolution_height" 0o900)
    (list "fullscreen" true)
    (list "texture_quality" "HIGH")
)

// Физические параметры
physics = (list
    (list "gravity" -0o12)
    (list "friction" 0o0)
    (list "max_velocity" 0o100)
)

// Персонаж игрока
player_stats = (list
    (list "health" 0o100)
    (list "stamina" 0o150)
    (list "inventory_size" 0o20)
)

// Враги
enemy_types = (list
    (list "goblin" (list "health" 0o30 "damage" 0o5))
    (list "orc" (list "health" 0o60 "damage" 0o10))
    (list "dragon" (list "health" 0o200 "damage" 0o25))
)

// Вычисляемые значения
base_damage = 0o10
weapon_multiplier = 0o2
total_damage = ?[base_damage]
'''

DATABASE_CONFIG = '''// Конфигурация базы данных
database_name = "production_db"

// Параметры подключения
connection = (list
    (list "host" "localhost")
    (list "port" 0o5432)
    (list "user" "admin")
    (list "password" "secret123")
)

// Настройки пула соединений
connection_pool = (list
    (list "min_connections" 0o2)
    (list "max_connections" 0o10)
    (list "timeout" 0o30)
)

// Репликации
replicas = (list
    (list "replica1" "192.168.1.101")
    (list "replica2" "192.168.1.102")
    (list "replica3" "192.168.1.103")
)

// Настройки резервного копирования
backup = (list
    (list "enabled" true)
    (list "schedule" "0 2 * * *")
    (list "retention_days" 0o30)
)

// Константы для вычислений
default_timeout = 0o60
query_timeout = ?[default_timeout]
transaction_timeout = (list
    ?[default_timeout]
    0o120
)
'''

def create_example_files():
    """Создает файлы с примерами конфигураций."""
    import os
    
    if not os.path.exists('examples'):
        os.makedirs('examples')
    
    with open('examples/web_server.conf', 'w') as f:
        f.write(WEB_SERVER_CONFIG)
    
    with open('examples/game_config.conf', 'w') as f:
        f.write(GAME_CONFIG)
    
    with open('examples/database.conf', 'w') as f:
        f.write(DATABASE_CONFIG)
    
    print("Созданы примеры конфигураций в папке 'examples/'")
    print("1. web_server.conf - конфигурация веб-сервера")
    print("2. game_config.conf - настройки игрового движка")
    print("3. database.conf - параметры базы данных")

if __name__ == '__main__':
    create_example_files()