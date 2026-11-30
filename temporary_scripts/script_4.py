"""
Считает три метрики:
  1. сколько в БД прилагательных (Word с pos='Adjective')
  2. сколько всего уникальных синонимов у прилагательных
  3. сколько из этих синонимов есть в БД как отдельные Word(pos='Adjective')
"""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from database.connection import SessionLocal
from database.database_models import Sense, Synonym, Word


def _chunks(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def stats(db: Session, lang: str | None = 'ru', chunk_size: int = 500) -> dict:
    # 1) количество прилагательных
    q = select(func.count(Word.id)).where(Word.pos == 'Adjective')
    if lang is not None:
        q = q.where(Word.lang == lang)
    adjectives_count = db.scalar(q) or 0

    # 2) уникальные синонимы прилагательных
    q = (
        select(Synonym.synonym)
        .join(Sense, Sense.id == Synonym.sense_id)
        .join(Word, Word.id == Sense.word_id)
        .where(Word.pos == 'Adjective')
    )
    if lang is not None:
        q = q.where(Word.lang == lang)
    synonym_list = list(db.scalars(q.distinct()).all())
    synonyms_count = len(synonym_list)

    # 3) сколько из синонимов существуют как Word(pos='Adjective')
    # чанками, чтобы не упираться в лимит параметров SQLite
    existing_adjective_synonyms: set[str] = set()
    for chunk in _chunks(synonym_list, chunk_size):
        q = select(Word.title).where(
            Word.title.in_(chunk),
            Word.pos == 'Adjective',
        )
        if lang is not None:
            q = q.where(Word.lang == lang)
        existing_adjective_synonyms.update(db.scalars(q.distinct()).all())

    return {
        'adjectives': adjectives_count,
        'synonyms': synonyms_count,
        'synonyms_as_adjective': len(existing_adjective_synonyms),
        'synonyms_not_found': sorted(
            set(synonym_list) - existing_adjective_synonyms
        ),
    }


def main() -> None:
    out_path = Path(__file__).resolve().parent / "synonyms_not_found.txt"

    with SessionLocal() as db:
        s = stats(db, lang='ru')

    print(f"прилагательных (Word.pos='Adjective'):  {s['adjectives']}")
    print(f"уникальных синонимов прилагательных:    {s['synonyms']}")
    print(f"из них есть как Word(pos='Adjective'):  {s['synonyms_as_adjective']}")

    if s['synonyms']:
        pct = s['synonyms_as_adjective'] / s['synonyms'] * 100
        print(f"доля найденных:                         {pct:.1f}%")

    print(f"\nсинонимов без статьи-прилагательного:   {len(s['synonyms_not_found'])}")
    print(f"записаны в {out_path}")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("# Синонимы прилагательных, у которых нет Word(pos='Adjective')\n")
        f.write(f"# Всего: {len(s['synonyms_not_found'])}\n\n")
        for title in s['synonyms_not_found']:
            f.write(f"{title}\n")


if __name__ == '__main__':
    main()