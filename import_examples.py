"""Добавить примеры к существующим русским значениям без сброса базы."""
import argparse
from pathlib import Path

from sqlalchemy import inspect

from builtin import default_registry
from crud import backfill_examples
from database.connection import SessionLocal, engine
from database.database_models import Example, Sense, Word
from main import PATH, iter_batches


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dump', type=Path, default=Path(__file__).with_name(PATH))
    args = parser.parse_args()
    if not args.dump.is_file():
        parser.error(f'Дамп не найден: {args.dump}')
    inspector = inspect(engine)
    if not all(inspector.has_table(model.__tablename__) for model in (Word, Sense)):
        parser.error('В выбранной базе нет таблиц word и sense')
    Example.__table__.create(engine, checkfirst=True)
    total = skipped = 0
    with SessionLocal() as db:
        for batch in iter_batches(default_registry(), 'ru', args.dump):
            added, missing = backfill_examples(db, batch)
            total += added
            skipped += missing
            print(f'Добавлено примеров: {total}. Не совпало значений: {skipped}', flush=True)


if __name__ == '__main__':
    main()
