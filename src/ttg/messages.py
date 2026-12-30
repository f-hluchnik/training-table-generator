"""Messages to the reader (warnings now, errors later) as a catalogue key plus values (D-093).

The core builds a `Message`; only `render` turns it into a sentence, in the language of the sheet. So the
checks stay free of wording and of the language, and a test can compare the two catalogues key by key.
Pure (D-013).
"""

from collections.abc import Mapping
from dataclasses import dataclass

from ttg.messages_cs import CZECH_MESSAGES
from ttg.messages_en import ENGLISH_MESSAGES
from ttg.texts import Language

# A catalogue entry is a template for `str.format`, or three templates for a counted noun (one, few, other),
# chosen by the message's `count` value with the language's plural rule.
Template = str | tuple[str, str, str]
COUNT = "count"

CATALOGUES: Mapping[Language, Mapping[str, Template]] = {
    Language.ENGLISH: ENGLISH_MESSAGES,
    Language.CZECH: CZECH_MESSAGES,
}
DECIMAL_SEPARATORS: Mapping[Language, str] = {Language.ENGLISH: ".", Language.CZECH: ","}


@dataclass(frozen=True)
class Message:
    """What to say: a key of the catalogue and the values for its `{placeholders}`, which may be messages."""

    key: str
    params: tuple[tuple[str, "str | int | float | Message"], ...] = ()  # pairs: a message is hashable


def message(key: str, /, **params: "str | int | float | Message") -> Message:
    return Message(key, tuple(params.items()))


def render(text: Message, language: Language) -> str:
    template = CATALOGUES[language][text.key]
    params = dict(text.params)
    if not isinstance(template, str):
        template = template[_plural_form(language, int(params[COUNT]))]  # type: ignore[arg-type]
    values = {name: _value(value, language) for name, value in params.items()}
    return template.format(**values)


def _value(value: "str | int | float | Message", language: Language) -> "str | int | _Decimal":
    if isinstance(value, Message):
        return render(value, language)
    if isinstance(value, float):
        return _Decimal(value, DECIMAL_SEPARATORS[language])
    return value


class _Decimal(float):
    """A number that writes its decimal point as the language does, whatever format spec the template gives."""

    separator: str

    def __new__(cls, value: float, separator: str) -> "_Decimal":
        number = super().__new__(cls, value)
        number.separator = separator
        return number

    def __format__(self, spec: str) -> str:
        return super().__format__(spec).replace(".", self.separator)


def _plural_form(language: Language, count: int) -> int:
    """Index of (one, few, other): English has two forms; Czech 1, 2–4 and the rest."""
    if count == 1:
        return 0
    if language is Language.CZECH and 2 <= count <= 4:
        return 1
    return 2
