"""Проверка активного подключения без вывода пароля и параметров URL."""
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database.connection import engine


def main() -> None:
    url = engine.url
    print('Рабочая папка:', Path.cwd())
    print('Драйвер:', url.drivername)
    if url.get_backend_name() == 'sqlite' and url.database not in (None, '', ':memory:'):
        path = Path(url.database).resolve()
        print('Файл базы:', path)
        print('Существует:', path.exists())
    else:
        print('База:', url.database)


if __name__ == '__main__':
    main()
