import unittest

from builtin import default_registry
from lang_parsers.en import EN_PARSER
from lang_parsers.ru import RU_PARSER


class ParserTests(unittest.TestCase):
    def test_ru_merges_synonyms_in_order(self):
        text = """= {{-ru-}} =
{{сущ-ru}}
==== Значение ====
# [[животное]] {{семантика|синонимы={{помета|разг.}}: [[котик]], кот}}
# второе значение
==== Синонимы ====
# кот, кошка
# —
= {{-uk-}} =
==== Значение ====
# другой язык"""
        self.assertEqual(RU_PARSER.extract(text, 'кот'), {
            'title': 'кот',
            'meanings': [
                {'lang': 'ru', 'pos': 'Noun', 'definition': 'животное',
                 'synonyms': ['котик', 'кот', 'кошка'], 'examples': []},
                {'lang': 'ru', 'pos': 'Noun', 'definition': 'второе значение',
                 'synonyms': [], 'examples': []},
            ],
        })

    def test_english_entry(self):
        text = """==English==
===Noun===
# A {{l|en|cat}}
#: {{syn|en|kitty|kitty}}"""
        self.assertEqual(EN_PARSER.extract(text, 'feline'), {
            'title': 'feline', 'lang': 'en',
            'meanings': [{'lang': 'en', 'pos': 'Noun',
                          'definition': 'A cat', 'synonyms': ['kitty']}],
        })

    def test_language_detection(self):
        registry = default_registry()
        self.assertEqual(registry.detect('= {{-ru-}} ='), [RU_PARSER])
        self.assertEqual(registry.detect('==English=='), [EN_PARSER])
        self.assertEqual(registry.detect('==French=='), [])

    def test_ru_piped_links_in_semantics(self):
        text = """= {{-ru-}} =
==== Значение ====
# зверь {{семантика|синонимы=[[кот|котик]], [[кошка|киса]]|антонимы=[[пёс]]}}"""
        meanings = RU_PARSER.extract(text, 'кот')['meanings']
        self.assertEqual(meanings[0]['synonyms'], ['котик', 'киса'])

    def test_en_piped_link_in_synonyms(self):
        text = """==English==
===Noun===
# A cat
#: {{syn|en|[[cat|kitty]]|feline}}"""
        meanings = EN_PARSER.extract(text, 'cat')['meanings']
        self.assertEqual(meanings[0]['synonyms'], ['kitty', 'feline'])

    # Сокращённые фрагменты статей «учёный», «Москва» и «и» из
    # ru.wiktionary.org (дамп 2026-12-01, CC BY-SA 4.0).
    def test_homonyms_have_independent_parts_of_speech(self):
        text = """= {{-ru-}} =
== {{з|(прилагательное)}} ==
{{прил ru 1a}}
==== Значение ====
# тот, кого [[учить|учили]], знающий
== {{з|(существительное)}} ==
{{сущ-ru|учёный|мо <п 1a>}}
==== Значение ====
# исследователь
==== Синонимы ====
# научный работник"""
        meanings = RU_PARSER.extract(text, 'учёный')['meanings']
        self.assertEqual([(m['pos'], m['synonyms']) for m in meanings],
                         [('Adjective', []), ('Noun', ['научный работник'])])

    def test_multiline_semantics(self):
        text = """= {{-ru-}} =
==== Значение ====
# {{собир.|ru}} жители, население [[Москва|Москвы]] [1] {{семантика|
|синонимы=[[москвич]]и
|антонимы=[[замкадыш]]и
}}
# следующее значение"""
        first, second = RU_PARSER.extract(text, 'Москва')['meanings']
        self.assertEqual(first['synonyms'], ['москвичи'])
        self.assertEqual(first['definition'], 'жители, население Москвы [1]')
        self.assertEqual(second['synonyms'], [])

    def test_pos_templates_and_heading_fallback(self):
        for template, expected in [('conj ru', 'Conjunction'), ('союз-ru', 'Conjunction'),
                                   ('prep ru', 'Preposition'), ('part ru', 'Particle'),
                                   ('з|(глагол II)', 'Verb')]:
            with self.subTest(template=template):
                text = '= {{-ru-}} =\n== {{' + template + '}} ==\n==== Значение ====\n# текст'
                self.assertEqual(RU_PARSER.extract(text, 'тест')['meanings'][0]['pos'], expected)

    def test_multiple_semantics_templates(self):
        text = """= {{-ru-}} =
==== Значение ====
# текст {{семантика|синонимы=а, б}} {{семантика|синонимы=б, в}}"""
        self.assertEqual(RU_PARSER.extract(text, 'тест')['meanings'][0]['synonyms'],
                         ['а', 'б', 'в'])

    def test_nested_synonym_group(self):
        text = """= {{-ru-}} =
==== Значение ====
# человек {{семантика|
|синонимы=дитя; {{синонимы|помета={{мн.|-}}|дети}}
}}"""
        self.assertEqual(RU_PARSER.extract(text, 'ребёнок')['meanings'][0]['synonyms'],
                         ['дитя', 'дети'])
