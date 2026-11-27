"""Проверки запуска преобразователя из командной строки."""

import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "src" / "main.py"
ERROR_STATUS = 1
ARGUMENT_ERROR_STATUS = 2


def run_cli(*args):
    """Запустить CLI с аргументами в отдельном процессе."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )


class CliTests(unittest.TestCase):
    """Проверки выходного файла, аргументов и сообщений об ошибках."""

    def setUp(self):
        """Создать временные пути с пробелами для каждого запуска."""
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.input = Path(folder) / "input config.txt"
        self.output = Path(folder) / "output config.toml"

    def test_writes_valid_toml(self):
        """Записать вложенную конфигурацию в корректный TOML."""
        source = r'([title: q(Текст "в кавычках" \ путь), ports: {0o120.}])'
        self.input.write_text(source, encoding="utf-8-sig")
        result = run_cli("--input", self.input, "--output", self.output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        with self.output.open("rb") as output:
            self.assertEqual(
                tomllib.load(output),
                {"title": 'Текст "в кавычках" \\ путь', "ports": [80]},
            )

    def test_syntax_error_preserves_previous_output(self):
        """Вывести координаты ошибки и сохранить предыдущий результат."""
        old_output = "port = 80\n"
        self.input.write_text("REM comment\n([port: 0o8])", encoding="utf-8")
        self.output.write_text(old_output, encoding="utf-8")
        result = run_cli("-i", self.input, "-o", self.output)
        self.assertEqual(result.returncode, ERROR_STATUS)
        self.assertIn("строка 2, столбец 9", result.stderr)
        self.assertEqual(self.output.read_text(encoding="utf-8"), old_output)

    def test_missing_input_file(self):
        """Завершиться с диагностикой при недоступном исходном файле."""
        result = run_cli("-i", self.input, "-o", self.output)
        self.assertEqual(result.returncode, ERROR_STATUS)
        self.assertIn("Ошибка", result.stderr)
        self.assertFalse(self.output.exists())

    def test_required_arguments(self):
        """Потребовать оба параметра командной строки."""
        result = run_cli("--input", self.input)
        self.assertEqual(result.returncode, ARGUMENT_ERROR_STATUS)
        self.assertIn("--output", result.stderr)

    def test_same_input_and_output(self):
        """Отклонить попытку записи результата на место исходника."""
        source = "([])"
        self.input.write_text(source, encoding="utf-8")
        result = run_cli("-i", self.input, "-o", self.input)
        self.assertEqual(result.returncode, ERROR_STATUS)
        self.assertEqual(self.input.read_text(encoding="utf-8"), source)
