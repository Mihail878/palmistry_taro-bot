"""Локализация: полнота и согласованность каталогов."""

from __future__ import annotations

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
