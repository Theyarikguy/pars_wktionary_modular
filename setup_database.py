from sqlalchemy.orm import DeclarativeBase
from database.connection import engine


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """
    Создание таблиц базы данных
    """
    # создаст файл app.db и все таблицы, если их нет
    Base.metadata.create_all(bind=engine)

def drop_db() -> None:
    """
    Удаление базы данных
    """
    Base.metadata.drop_all(bind=engine)
