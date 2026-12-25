import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from crud import save_batch
from setup_database import Base
from temporary_scripts.scripts import categorize_adjective_synonyms


class AdjectiveReportTests(unittest.TestCase):
    def test_counts_only_russian_adjective_senses(self):
        engine = create_engine('sqlite://')
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)

        def entry(title, pos='Adjective', lang='ru', count=1, synonyms=()):
            return {'title': title, 'meanings': [
                {'lang': lang, 'pos': pos, 'definition': str(i), 'synonyms': synonyms}
                for i in range(count)
            ]}

        with Session(engine) as db:
            self.assertFalse(any(categorize_adjective_synonyms(db).values()))
            save_batch(db, [
                entry('исходный', synonyms=['первый', 'второй', 'третий', 'иной', 'нет']),
                entry('первый'),
                entry('первый', pos='Noun', synonyms=['лишний']),
                entry('второй', count=2),
                entry('третий', pos='Noun'),
                entry('иной', lang='en', synonyms=['чужой']),
                entry('другой', synonyms=['первый']),
            ])
            self.assertEqual(categorize_adjective_synonyms(db), {
                'no_article': ['иной', 'нет', 'третий'],
                'one_meaning': ['первый'],
                'many_meanings': ['второй'],
            })
