"""Сравнение статьи из дампа со значениями и синонимами в БД."""
import argparse
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database.connection import SessionLocal
from database.database_models import Sense, Word
from main import PATH, get_article_by_title

LANG = 'ru'


def get_words_from_db(title: str, lang: str | None = LANG) -> list[Word]:
    with SessionLocal() as db:
        stmt = (
            select(Word)
            .where(Word.title == title)
            .options(selectinload(Word.senses).selectinload(Sense.synonyms))
            .order_by(Word.lang, Word.pos)
        )
        if lang is not None:
            stmt = stmt.where(Word.lang == lang)
        return list(db.execute(stmt).scalars().all())


# ---------------------------------------------------------------------------
# 3. Печать
# ---------------------------------------------------------------------------

def print_article(wikitext: str, title: str) -> None:
    print("=" * 72)
    print(f"WIKITEXT ИЗ ДАМПА: {title!r}")
    print("=" * 72)
    print(wikitext)
    print()


def print_db(words: list[Word], title: str) -> None:
    print("=" * 72)
    print(f"ЗАПИСИ В БД: {title!r} (lang={LANG})")
    print("=" * 72)

    if not words:
        print("(слово в БД не найдено)")
        return

    total_senses = sum(len(w.senses) for w in words)
    print(f"Записей Word: {len(words)}, всего значений: {total_senses}\n")

    for word in words:
        pos = word.pos or '?'
        print(f"[{word.lang}/{pos}] (word_id={word.id}, senses={len(word.senses)})")

        if not word.senses:
            print("  (нет значений)\n")
            continue

        for sense in word.senses:
            print(f"  {sense.sense_no}. {sense.definition}")
        print()


def print_synonyms(words: list[Word], title: str) -> None:
    """Отдельный блок: синонимы из БД по каждому значению + общий список."""
    print("=" * 72)
    print(f"СИНОНИМЫ ИЗ БД: {title!r} (lang={LANG})")
    print("=" * 72)

    if not words:
        print("(слово в БД не найдено)\n")
        return

    total = sum(len(s.synonyms) for w in words for s in w.senses)
    if total == 0:
        print("(синонимов в БД нет)\n")
        return

    all_synonyms: list[str] = []
    seen: set[str] = set()

    # --- по каждому значению ---
    for word in words:
        pos = word.pos or '?'
        for sense in word.senses:
            if not sense.synonyms:
                continue
            print(f"[{word.lang}/{pos}] sense {sense.sense_no}: "
                  f"{sense.definition[:60]}…")
            for syn in sorted(s.synonym for s in sense.synonyms):
                print(f"    - {syn}")
                if syn not in seen:
                    seen.add(syn)
                    all_synonyms.append(syn)
            print()

    # --- общий список ---
    print("-" * 72)
    print(f"Всего вхождений: {total}")
    print(f"Уникальных синонимов: {len(all_synonyms)}\n")
    print("Общий список:")
    for syn in sorted(all_synonyms):
        print(f"  {syn}")
    print()


# ---------------------------------------------------------------------------
# 4. Точка входа
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('title', nargs='?', default='пачка')
    parser.add_argument('--dump', type=Path, default=Path(__file__).resolve().parents[1] / PATH)
    args = parser.parse_args()
    if not args.dump.is_file():
        parser.error(f'Дамп не найден: {args.dump}')
    text = get_article_by_title(str(args.dump), args.title)
    if text is None:
        print(f'Статья {args.title!r} не найдена в {args.dump}')
    else:
        print_article(text, args.title)
    words = get_words_from_db(args.title)
    print_db(words, args.title)
    print_synonyms(words, args.title)


if __name__ == '__main__':
    main()
