"""Статистика синонимов русских прилагательных и выгрузка по числу значений."""
import argparse
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.connection import SessionLocal
from database.database_models import Sense, Synonym, Word


def categorize_adjective_synonyms(db: Session, lang: str = 'ru') -> dict[str, list[str]]:
    adjective = (Word.lang == lang, Word.pos == 'Adjective')
    synonyms = (
        select(Synonym.synonym.label('title'))
        .join(Sense, Sense.id == Synonym.sense_id)
        .join(Word, Word.id == Sense.word_id)
        .where(*adjective).distinct().subquery()
    )
    counts = (
        select(Word.title, func.count(Sense.id).label('n'))
        .join(Sense, Sense.word_id == Word.id)
        .where(*adjective).group_by(Word.title).subquery()
    )
    query = (
        select(synonyms.c.title, counts.c.n)
        .outerjoin(counts, counts.c.title == synonyms.c.title)
        .order_by(synonyms.c.title)
    )
    groups = {'no_article': [], 'one_meaning': [], 'many_meanings': []}
    for title, count in db.execute(query):
        if not count:
            groups['no_article'].append(title)
        elif count == 1:
            groups['one_meaning'].append(title)
        else:
            groups['many_meanings'].append(title)
    return groups


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    with SessionLocal() as db:
        adjectives = db.scalar(select(func.count(Word.id)).where(
            Word.lang == 'ru', Word.pos == 'Adjective'))
        groups = categorize_adjective_synonyms(db)

    total = sum(map(len, groups.values()))
    found = total - len(groups['no_article'])
    print(f'Прилагательных: {adjectives}, уникальных синонимов: {total}')
    print(f'Найдено среди прилагательных: {found} ({found / total if total else 0:.1%})')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, titles in groups.items():
        path = args.output_dir / f'{name}.txt'
        path.write_text('\n'.join(titles), encoding='utf-8')
        print(f'{path}: {len(titles)}')


if __name__ == '__main__':
    main()
