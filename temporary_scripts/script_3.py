"""Статистика частей речи и диагностика статьи по текущему русскому парсеру."""
import argparse
import re
import sys
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select

from common import find_headings
from crud import select_target
from database.connection import SessionLocal
from database.database_models import Word
from lang_parsers.ru import RU_PARSER, RU_POS_LANG_RE, _get_section
from main import PATH, get_article_by_title


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('title', nargs='?', help='по умолчанию случайное слово без части речи')
    parser.add_argument('--dump', type=Path, default=Path(__file__).resolve().parents[1] / PATH)
    args = parser.parse_args()
    with SessionLocal() as db:
        total, known = db.execute(
            select(func.count(Word.id), func.count(Word.pos)).where(Word.lang == 'ru')
        ).one()
        print(f'Всего ru: {total}, с pos: {known}, без pos: {total - known}')
        title = args.title or db.scalar(
            select(Word.title).where(Word.lang == 'ru', Word.pos.is_(None))
            .order_by(func.random()).limit(1)
        )
        if title is None:
            return
        select_target(db, title)

    if not args.dump.is_file():
        parser.error(f'Дамп не найден: {args.dump}')
    text = get_article_by_title(str(args.dump), title)
    if not text:
        print(f'Статья {title!r} не найдена в дампе')
        return
    lines = _get_section(text).splitlines()
    headings = find_headings(lines)
    for idx, (start, _, name) in enumerate(headings):
        if name != 'Морфологические и синтаксические свойства':
            continue
        end = headings[idx + 1][0] if idx + 1 < len(headings) else len(lines)
        morph = '\n'.join(lines[start + 1:end])
        print(morph.strip()[:1500])
        print('Шаблоны:', re.findall(r'\{\{\s*([^|}\n]+)', morph)[:10])
        print('Шаблоны с языком ru:', RU_POS_LANG_RE.findall(morph))
    print('Результат текущего парсера:')
    for sense in RU_PARSER.extract(text, title)['meanings']:
        print(f"[{sense['pos'] or '?'}] {sense['definition']}")


if __name__ == '__main__':
    main()
