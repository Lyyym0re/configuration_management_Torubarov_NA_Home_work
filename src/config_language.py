"""Разбор конфигурации и вычисление констант."""

from operator import add, sub
from pathlib import Path

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import UnexpectedInput, VisitError


BINARY_OPERATIONS = {"+": add, "-": sub, "max": max}
OPERAND_COUNT = 2
RESULT_COUNT = 1
PARSER = Lark.open(
    Path(__file__).with_name("grammar.lark"),
    parser="lalr",
    maybe_placeholders=False,
    propagate_positions=True,
)


class ConfigError(ValueError):
    """Ошибка во входной конфигурации."""


def located_error(position, detail):
    """Добавить к сообщению строку и столбец."""
    return ConfigError(
        f"строка {position.line}, столбец {position.column}: {detail}"
    )


def apply_operation(stack, operation):
    """Заменить два верхних операнда результатом операции."""
    if len(stack) < OPERAND_COUNT:
        raise located_error(
            operation, f"для операции {operation!s} нужны два операнда"
        )
    right = stack.pop()
    left = stack.pop()
    if not isinstance(left, int) or not isinstance(right, int):
        raise located_error(operation, "операнды должны быть целыми числами")
    function = BINARY_OPERATIONS[operation.removesuffix("()")]
    stack.append(function(left, right))


class ConfigTransformer(Transformer):
    """Преобразовать дерево разбора в значения Python."""

    def __init__(self):
        """Создать хранилище констант для одного входного файла."""
        super().__init__()
        self.constants = {}

    def start(self, children):
        """Вернуть корневой словарь после вычисления объявлений."""
        return children[-1]

    def declaration(self, children):
        """Сохранить значение под новым именем."""
        value, name = children
        if name in self.constants:
            raise located_error(name, f"константа {name!s} уже объявлена")
        self.constants[str(name)] = value

    def octal(self, children):
        """Преобразовать восьмеричный литерал в целое число."""
        (token,) = children
        return int(token, base=8)

    def decimal(self, children):
        """Преобразовать десятичный операнд в целое число."""
        (token,) = children
        try:
            return int(token)
        except ValueError as error:
            raise located_error(token, "слишком длинное число") from error

    def string(self, children):
        """Убрать обрамление q(...) и сохранить текст строки."""
        (token,) = children
        return token.removeprefix("q(").removesuffix(")")

    def array(self, children):
        """Сохранить элементы массива в исходном порядке."""
        return children

    def pair(self, children):
        """Вернуть имя и значение поля словаря."""
        name, value = children
        return name, value

    def dictionary(self, children):
        """Собрать словарь и проверить уникальность ключей."""
        result = {}
        for name, value in children:
            if name in result:
                raise located_error(name, f"повтор ключа {name!s}")
            result[str(name)] = value
        return result

    def reference(self, children):
        """Подставить значение ранее объявленной константы."""
        (name,) = children
        if name == "max" and name not in self.constants:
            return Token.new_borrow_pos("OPERATOR", "max", name)
        if name not in self.constants:
            raise located_error(name, f"константа {name!s} не объявлена")
        return self.constants[str(name)]

    @v_args(meta=True)
    def expression(self, meta, children):
        """Вычислить постфиксное выражение с помощью стека."""
        stack = []
        for item in children:
            if isinstance(item, Token):
                apply_operation(stack, item)
            else:
                stack.append(item)
        if len(stack) != RESULT_COUNT:
            raise located_error(meta, "выражение должно давать одно значение")
        return stack.pop()


def parse_config(source):
    """Вернуть корневой словарь или сообщить об ошибке конфигурации."""
    try:
        tree = PARSER.parse(source)
        return ConfigTransformer().transform(tree)
    except UnexpectedInput as error:
        detail = f"синтаксическая ошибка\n{error.get_context(source).rstrip()}"
        raise located_error(error, detail) from error
    except VisitError as error:
        if isinstance(error.orig_exc, ConfigError):
            raise error.orig_exc from error
        raise
