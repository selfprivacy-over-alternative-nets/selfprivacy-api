"""
A localization module that loads strings from JSONs in the locale directory.

It provides a function to get a localized string by its ID.
If the string is not found in the current locale, it will try to find it in the default locale.
If the string is not found in the default locale, it will return the ID.

The locales are loaded into the memory at the api startup and kept in a singleton.
"""

from abc import ABC, abstractmethod
import gettext
from pathlib import Path
from typing import Any, Optional
from importlib.resources import files as pkg_files

from opentelemetry import trace

from selfprivacy_api.utils.singleton_metaclass import SingletonMetaclass

DEFAULT_LOCALE = "en"
_DOMAIN = "messages"
_LOCALE_DIR = pkg_files("selfprivacy_api") / "locale"

tracer = trace.get_tracer(__name__)


class Localization(metaclass=SingletonMetaclass):
    """Localization class."""

    def __init__(self):
        self.supported_locales = [
            p.name for p in Path(str(_LOCALE_DIR)).iterdir() if p.is_dir()
        ]

    def get_locale(self, locale: Optional[str]) -> str:
        if not locale:
            return DEFAULT_LOCALE
        for token in locale.split(","):
            lang = token.split(";", 1)[0].strip().lower()
            base = lang.split("-", 1)[0]
            for candidate in (lang, base):
                if candidate in self.supported_locales:
                    return candidate
        return DEFAULT_LOCALE


class Translation(ABC):
    @staticmethod
    @abstractmethod
    def translate(locale: str, text: str) -> str:
        """Translate the message to the given locale"""
        ...


class TranslateSystemMessage(Translation):
    @staticmethod
    def translate(locale: str, text: str) -> str:
        t = gettext.translation(
            _DOMAIN, localedir=str(_LOCALE_DIR), languages=[locale], fallback=True
        )
        return t.gettext(text)


def message_arg(text: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Keep a nested gettext message serializable until its locale is known."""
    return {"msgid": text, "args": args}


def render_message(text: str, locale: str, args: dict[str, Any] | None = None) -> str:
    """Translate a message and any nested arguments created with message_arg."""
    translated = TranslateSystemMessage.translate(text=text, locale=locale)
    if not args:
        return translated

    return translated % {
        key: (
            render_message(value["msgid"], locale, value.get("args"))
            if isinstance(value, dict) and isinstance(value.get("msgid"), str)
            else value
        )
        for key, value in args.items()
    }


def get_locale(info):
    return info.context.get("locale") if info.context.get("locale") else DEFAULT_LOCALE
