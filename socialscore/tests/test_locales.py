"""Локализация: полнота и согласованность каталогов."""

from __future__ import annotations

import ast
import pathlib
import re
import string

import pytest

from socialscore.bot.keyboards.callbacks import NOTES
from socialscore.core.capabilities import CHANNEL_CAPABILITIES, PROFILE_CAPABILITIES
from socialscore.locales import Translator, t
from socialscore.locales.en import MESSAGES as EN
from socialscore.locales.ru import MESSAGES as RU
from socialscore.ratings.channel import CHANNEL_COMPONENTS
from socialscore.ratings.profile import PROFILE_COMPONENTS


def test_catalogs_have_identical_keys() -> None:
    assert set(RU) == set(EN), {
        "only_ru": sorted(set(RU) - set(EN)),
        "only_en": sorted(set(EN) - set(RU)),
    }


def test_no_empty_translations() -> None:
    empty = [key for key, value in RU.items() if key != "pro.no_expiry" and not value]
    assert empty == []


@pytest.mark.parametrize("locale", ["ru", "en"])
def test_placeholders_match_between_locales(locale: str) -> None:
    """В обоих языках у строки должен быть один и тот же набор подстановок."""
    formatter = string.Formatter()

    def placeholders(template: str) -> set[str]:
        return {
            field
            for _, field, _, _ in formatter.parse(template)
            if field is not None
        }

    mismatched = {
        key: (placeholders(RU[key]), placeholders(EN[key]))
        for key in RU
        if placeholders(RU[key]) != placeholders(EN[key])
    }
    assert mismatched == {}


def test_every_capability_has_a_name() -> None:
    for registry in (CHANNEL_CAPABILITIES, PROFILE_CAPABILITIES):
        for key in registry:
            assert f"cap.{key}" in RU, f"нет перевода cap.{key}"


def test_every_capability_note_exists() -> None:
    for registry in (CHANNEL_CAPABILITIES, PROFILE_CAPABILITIES):
        for capability in registry.values():
            if capability.note_key:
                assert capability.note_key in RU
            if capability.alternative_key:
                assert capability.alternative_key in RU


def test_every_rating_component_has_a_name() -> None:
    for component in (*CHANNEL_COMPONENTS, *PROFILE_COMPONENTS):
        assert f"cap.{component.key}" in RU


def test_note_codes_resolve() -> None:
    for note_key, alternative_key in NOTES.values():
        assert note_key in RU
        if alternative_key:
            assert alternative_key in RU


def test_unknown_key_returns_itself() -> None:
    assert t("definitely.missing.key") == "definitely.missing.key"


def test_translator_falls_back_to_default_locale() -> None:
    assert Translator("de").locale == "ru"


def test_html_tags_are_balanced() -> None:
    """Telegram разорвёт сообщение с незакрытым тегом."""
    opening = re.compile(r"<(b|i|code|u|s|a)>")
    for catalog in (RU, EN):
        for key, template in catalog.items():
            for tag in set(opening.findall(template)):
                assert template.count(f"<{tag}>") == template.count(f"</{tag}>"), (
                    key,
                    tag,
                )


def _literal_keys_in_sources() -> dict[str, list[str]]:
    """Все ключи-литералы, которые код передаёт в переводчик.

    Ловит ровно ту ошибку, из-за которой в истории однажды печаталось
    слово «history.row»: ключ переименовали в каталоге, а вызов остался.
    Переводчик по дизайну возвращает неизвестный ключ как есть, поэтому
    такое расхождение незаметно в рантайме и обязано падать в тестах.
    """
    package = pathlib.Path(__file__).resolve().parent.parent / "socialscore"
    found: dict[str, list[str]] = {}
    for path in package.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else None
            )
            if name not in {"t", "tr", "plural"}:
                continue
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                found.setdefault(first.value, []).append(
                    str(path.relative_to(package.parent))
                )
    return found


def test_every_key_used_in_code_exists() -> None:
    used = _literal_keys_in_sources()
    assert used, "ключи в коде не нашлись — сломался разбор исходников"
    missing = {key: where for key, where in used.items() if key not in RU}
    assert not missing, missing


def test_every_key_used_in_code_is_translated() -> None:
    used = _literal_keys_in_sources()
    missing = {key: where for key, where in used.items() if key not in EN}
    assert not missing, missing


def test_every_message_call_fills_its_placeholders() -> None:
    """Вызов с литеральным ключом обязан передать все подстановки.

    Если не передать, Telegram покажет человеку сырое «{name}»: форматер
    не падает, а возвращает шаблон как есть. Такой текст легко не
    заметить при ручной проверке, поэтому ищем статически.
    """
    import string

    from socialscore.locales.ru import MESSAGES as CATALOG

    def placeholders(template: str) -> set[str]:
        return {
            name
            for _, name, _, _ in string.Formatter().parse(template)
            if name
        }

    problems: list[str] = []
    package = pathlib.Path(__file__).resolve().parent.parent / "socialscore"
    for path in package.rglob("*.py"):
        if "__pycache__" in path.parts or path.parent.name == "locales":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name not in {"t", "tr"}:
                continue
            first = node.args[0]
            if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
                continue
            if first.value not in CATALOG:
                continue
            missing = placeholders(CATALOG[first.value]) - {
                kw.arg for kw in node.keywords if kw.arg
            }
            if missing:
                problems.append(
                    f"{path.name}:{node.lineno} {first.value} → нет {sorted(missing)}"
                )

    assert not problems, "\n".join(problems)
