"""Командная строка транслятора учебного языка в TOML."""

import argparse
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import tomli_w

from config_language import ConfigError, parse_config


def parse_args(argv):
    """Прочитать обязательные пути входного и выходного файлов."""
    parser = argparse.ArgumentParser(
        description="Преобразовать учебную конфигурацию варианта 23 в TOML."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="входной файл UTF-8"
    )
    parser.add_argument(
        "-o", "--output", required=True, type=Path, help="выходной файл TOML"
    )
    return parser.parse_args(argv)


def write_output(path, content):
    """Записать результат и заменить целевой файл после успешной записи."""
    with NamedTemporaryFile(
        dir=path.parent, suffix=".tmp", delete=False
    ) as temporary:
        temporary_path = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def main(argv=None):
    """Преобразовать файл и вернуть код завершения команды."""
    args = parse_args(argv)
    try:
        if args.input.resolve() == args.output.resolve():
            raise ConfigError("входной и выходной пути совпадают")
        source = args.input.read_text(encoding="utf-8-sig")
        result = tomli_w.dumps(parse_config(source))
        write_output(args.output, result.encode("utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
