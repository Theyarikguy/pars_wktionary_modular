from sqlalchemy.orm import Session, selectinload

from database.database_models import Word, Sense, Synonym, Example

from sqlalchemy import func, insert, inspect, select


def save_batch(db: Session, batch: list[dict]) -> int:
    if not batch:
        return 0

    # собираем все ключи (title, lang, pos), которые есть в батче
    all_keys: set[tuple[str, str, str | None]] = set()
    for data in batch:
        title = data['title']
        for item in data.get('meanings', []):
            all_keys.add((title, item.get('lang', 'ru'), item.get('pos')))

    if all_keys:
        existing_rows = db.execute(
            select(Word.title, Word.lang, Word.pos)
            .where(Word.title.in_({t for t, _, _ in all_keys}))
        ).all()
        existing = {(r.title, r.lang, r.pos) for r in existing_rows}
    else:
        existing = set()

    words: list[Word] = []
    for data in batch:
        title = data['title']

        # группируем значения одного title по (lang, pos)
        groups: dict[tuple[str, str | None], list[dict]] = {}
        for item in data.get('meanings', []):
            key = (item.get('lang', 'ru'), item.get('pos'))
            groups.setdefault(key, []).append(item)

        for (lang, pos), items in groups.items():
            key = (title, lang, pos)
            if key in existing:
                continue

            senses: list[Sense] = []
            counter = 0
            for item in items:
                definition = (item.get('definition') or '').strip()
                if not definition:
                    continue
                counter += 1

                seen = set()
                synonyms = []
                for s in item.get('synonyms', []):
                    s = (s or '').strip()
                    if not s or s in seen:
                        continue
                    seen.add(s)
                    synonyms.append(Synonym(synonym=s))

                senses.append(Sense(
                    sense_no=counter,
                    definition=definition,
                    synonyms=synonyms,
                    examples=[Example(example_no=n, **example)
                              for n, example in enumerate(item.get('examples', []), 1)],
                ))

            if not senses:
                continue

            words.append(Word(
                title=title,
                lang=lang,
                pos=pos,
                senses=senses,
            ))
            existing.add(key)   # защита от дублей внутри батча

    db.add_all(words)
    db.commit()
    return len(words)
def show_nums(db: Session):
    """Сохраняет пачку распарсенных страниц одним коммитом."""

    query = select(func.count()).select_from(Word)
    total = db.scalar(query)
    print(total)

def select_target(db: Session, target: str):
    """Возвращает все Word с заданным title вместе со значениями и синонимами."""
    query = (
        select(Word)
        .where(Word.title == target)
        .options(
            selectinload(Word.senses).selectinload(Sense.synonyms)
        )
        .order_by(Word.lang, Word.pos)
    )
    has_examples = inspect(db.connection()).has_table(Example.__tablename__)
    if has_examples:
        query = query.options(selectinload(Word.senses).selectinload(Sense.examples))
    words = db.execute(query).scalars().all()

    if not words:
        print(f"page not found: {target}")
        return []

    print(f"Page: {target} ({len(words)} lexeme(s))")

    for word in words:
        label = f"{word.lang}/{word.pos}" if word.pos else word.lang
        print(f"  [{label}] (id={word.id}), {word.pos}")
        for sense in word.senses:
            syns = ', '.join(s.synonym for s in sense.synonyms) or '—'
            print(f"    {sense.sense_no}. {sense.definition} | синонимы: {syns}")

            if has_examples:
                for example in sense.examples:
                    print(f'       ◆ {example.text}')

    return words

def backfill_examples(db: Session, batch: list[dict]) -> tuple[int, int]:
    """Дополняет только пустые наборы примеров при точном совпадении значения."""
    pending = {}
    for entry in batch:
        counters = {}
        for item in entry['meanings']:
            definition = item['definition'].strip()
            if not definition:
                continue
            key = (entry['title'], item['lang'], item['pos'])
            counters[key] = counters.get(key, 0) + 1
            if item.get('examples'):
                pending[(*key, counters[key], definition)] = item['examples']

    added = 0
    titles = sorted({key[0] for key in pending})
    for start in range(0, len(titles), 500):
        query = (
            select(Word.title, Word.lang, Word.pos, Sense.sense_no, Sense.definition,
                   Sense.id, Sense.examples.any())
            .join(Sense).where(Word.title.in_(titles[start:start + 500]))
        )
        rows = []
        for *key, sense_id, populated in db.execute(query):
            examples = pending.pop(tuple(key), None)
            if examples and not populated:
                rows.extend(dict(example, sense_id=sense_id, example_no=n)
                            for n, example in enumerate(examples, 1))
        if rows:
            db.execute(insert(Example), rows)
            added += len(rows)
    db.commit()
    return added, len(pending)
