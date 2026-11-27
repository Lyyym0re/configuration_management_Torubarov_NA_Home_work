"""Проверки синтаксиса и вычисления констант."""

import unittest

from config_language import ConfigError, parse_config


class ConfigLanguageTests(unittest.TestCase):
    """Проверки преобразования входного текста в значения Python."""

    def test_comments_and_literals(self):
        """Распознать оба вида комментариев, числа и строки."""
        source = """REM Однострочный комментарий
        /* Многострочный
           комментарий */
        ([
            lower: 0o17,
            upper: 0O21,
            title: q(REM /* обычный текст */),
            empty: q()
        ])
        REM"""
        self.assertEqual(
            parse_config(source),
            {
                "lower": 15,
                "upper": 17,
                "title": "REM /* обычный текст */",
                "empty": "",
            },
        )

    def test_nested_arrays_and_dictionaries(self):
        """Разобрать вложенные и пустые контейнеры."""
        source = "([items: { 0o0. { q(текст). }. ([empty: ([]),]). {}. }])"
        self.assertEqual(
            parse_config(source),
            {"items": [0, ["текст"], {"empty": {}}, []]},
        )
        self.assertEqual(parse_config("([])"), {})

    def test_postfix_operations(self):
        """Вычислить цепочку сложения, вычитания и максимума."""
        source = """
            0o10 -> base
            $base 1 +$ -> limit
            ([number: $limit 0O2 - 4 max$, negative: $1 5 -$])
        """
        self.assertEqual(parse_config(source), {"number": 7, "negative": -4})

    def test_max_as_constant_and_function(self):
        """Различить константу max и явную запись функции max()."""
        source = "0o4 -> max ([value: $max 0o6 max()$])"
        self.assertEqual(parse_config(source), {"value": 6})

    def test_reference_to_any_value(self):
        """Подставить строку, массив и словарь внутрь контейнеров."""
        source = """
            q(готово) -> status
            { $status$. } -> states
            ([options: $states$]) -> config
            ([items: { $config$. }])
        """
        self.assertEqual(
            parse_config(source), {"items": [{"options": ["готово"]}]}
        )

    def test_constant_scope_is_per_file(self):
        """Начинать каждый разбор с пустого набора констант."""
        parse_config("0o1 -> x ([])")
        with self.assertRaisesRegex(ConfigError, "x не объявлена"):
            parse_config("([value: $x$])")

    def test_syntax_errors(self):
        """Отклонить неправильные числа, имена и разделители."""
        examples = (
            "([value: 8])",
            "([value: 0o18])",
            "([value: $0o18 1 + +$])",
            "([bad1: 0o1])",
            "([value: {0o1}])",
            "([a: 0o1 b: 0o2])",
            "([value: q(без скобки])",
            "/* комментарий без закрытия",
            "([value: $$])",
            "0o1",
        )
        for source in examples:
            with self.subTest(source=source):
                with self.assertRaisesRegex(
                    ConfigError, r"строка \d+, столбец \d+: синтаксическая"
                ):
                    parse_config(source)

    def test_semantic_errors(self):
        """Сообщить о повторах и некорректных выражениях."""
        examples = (
            ("([a: 0o1, a: 0o2])", "повтор ключа a"),
            ("0o1 -> x 0o2 -> x ([])", "константа x уже объявлена"),
            ("$x$ -> y 0o1 -> x ([])", "константа x не объявлена"),
            ("([a: $1 +$])", "нужны два операнда"),
            ("([a: $1 2$])", "должно давать одно значение"),
            ("q(текст) -> x ([a: $x 1 +$])", "целыми числами"),
        )
        for source, message in examples:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ConfigError, message):
                    parse_config(source)
