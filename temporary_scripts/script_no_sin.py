"""
Сравнивает статью из дампа Викисловаря с тем, что сохранено в БД.
Выводит:
  - wikitext статьи из дампа
  - записи Word / Sense из БД
  - синонимы из БД: по каждому значению + общий список

Слово задаётся в переменной TITLE ниже.
"""

import bz2
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import mwxml
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from database.connection import SessionLocal
from database.database_models import Sense, Word


# ---------------------------------------------------------------------------
# НАСТРОЙКИ
# ---------------------------------------------------------------------------

TITLE = "пачка"
LANG = "ru"
PATH = "ruwiktionary-20260101-pages-articles-multistream.xml.bz2"


# ---------------------------------------------------------------------------
# 1. Чтение статьи из дампа
# ---------------------------------------------------------------------------

def get_article_from_dump(dump_path: str, title: str) -> str | None:
    with bz2.open(dump_path, "rb") as f:
        dump = mwxml.Dump.from_file(f)
        for page in dump:
            if page.title != title:
                continue
            last_rev = None
            for rev in page:
                last_rev = rev
            return last_rev.text if last_rev else None
    return None


# ---------------------------------------------------------------------------
# 2. Чтение данных из БД
# ---------------------------------------------------------------------------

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

def print_article(wikitext: str) -> None:
    print("=" * 72)
    print(f"WIKITEXT ИЗ ДАМПА: {TITLE!r}")
    print("=" * 72)
    print(wikitext)
    print()


def print_db(words: list[Word]) -> None:
    print("=" * 72)
    print(f"ЗАПИСИ В БД: {TITLE!r} (lang={LANG})")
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


def print_synonyms(words: list[Word]) -> None:
    """Отдельный блок: синонимы из БД по каждому значению + общий список."""
    print("=" * 72)
    print(f"СИНОНИМЫ ИЗ БД: {TITLE!r} (lang={LANG})")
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
    print(f"Слово: {TITLE!r}\n")

    wikitext = get_article_from_dump(PATH, TITLE)
    if wikitext is None:
        print(f"статья {TITLE!r} не найдена в {PATH}\n")
    else:
        print_article(wikitext)

    words = get_words_from_db(TITLE)
    print_db(words)
    print_synonyms(words)


if __name__ == '__main__':
    main()