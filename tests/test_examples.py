import unittest

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from crud import backfill_examples, save_batch
from database.database_models import Example, Sense, Word
from lang_parsers.ru import RU_PARSER
from setup_database import Base


class ExampleTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://')
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.addCleanup(self.db.close)
        self.entry = RU_PARSER.extract("""= {{-ru-}} =
{{сущ-ru}}
==== Значение ====
# светило {{пример|Мороз и {{выдел|солнце}}; день чудесный!|А. С. Пушкин|Зимнее утро|1829|и=НКРЯ}} {{пример|[[солнце|Солнце]] взошло.}}
# обращение {{пример|текст=Моё {{выдел|солнце}}!
|автор=Автор|издание=Журнал|дата издания=2000}}
# без примеров {{пример|}} <!-- {{пример|скрыто}} -->""", 'солнце')

    def test_round_trip(self):
        save_batch(self.db, [self.entry])
        word = self.db.scalar(select(Word))
        first, second, third = word.senses
        self.assertEqual(first.definition, 'светило')
        a, b = first.examples
        self.assertEqual(a.text, 'Мороз и солнце; день чудесный!')
        self.assertEqual(b.text, 'Солнце взошло.')
        self.assertEqual((a.example_no, b.example_no), (1, 2))
        self.assertEqual(Example.__table__.columns.keys(), ['sense_id', 'example_no', 'text'])
        example, = second.examples
        self.assertEqual(example.text, 'Моё солнце!')
        self.assertEqual(example.sense_id, second.id)
        self.assertEqual(third.examples, [])
        self.db.delete(word)
        self.db.commit()
        self.assertIsNone(self.db.scalar(select(Example)))

    def test_backfill_skips_mismatch_and_is_repeatable(self):
        Example.__table__.drop(self.engine)
        old = dict(self.entry, meanings=[dict(m, examples=[]) for m in self.entry['meanings']])
        old['meanings'][1]['definition'] = 'другое значение'
        save_batch(self.db, [old])
        Example.__table__.create(self.engine)
        self.assertEqual(backfill_examples(self.db, [self.entry]), (2, 1))
        self.assertEqual(backfill_examples(self.db, [self.entry]), (0, 1))
        self.assertEqual([e.sense.sense_no for e in self.db.scalars(select(Example))], [1, 1])
