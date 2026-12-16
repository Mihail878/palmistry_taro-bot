"""Описание тарифов и их лимитов."""

from __future__ import annotations

from dataclasses import dataclass

from socialscore.config import Settings
from socialscore.db.models import Plan


@dataclass(frozen=True, slots=True)
class PlanLimits:
    """Что входит в тариф.

    Каждое поле обязано на что-то влиять в коде: лишний флаг здесь
    превращается в обещание на карточке PRO, за которым ничего нет.
    """

    plan: Plan
    max_channels: int
    history_days: int
    comparison: bool
    activity_charts: bool
    export: bool
    alerts: bool


PLAN_LIMITS: dict[Plan, PlanLimits] = {
    Plan.FREE: PlanLimits(
        plan=Plan.FREE,
        max_channels=1,
        history_days=7,
        comparison=False,
        activity_charts=False,
        export=False,
        alerts=False,
    ),
    Plan.PRO: PlanLimits(
        plan=Plan.PRO,
        max_channels=10,
        history_days=365,
        comparison=True,
        activity_charts=True,
        export=True,
        alerts=True,
    ),
}


def limits_for(plan: Plan, settings: Settings | None = None) -> PlanLimits:
    """Лимиты тарифа; значения из .env перекрывают значения по умолчанию."""
    base = PLAN_LIMITS[plan]
    if settings is None:
        return base
    if plan is Plan.FREE:
        return PlanLimits(
            plan=Plan.FREE,
            max_channels=settings.free_max_channels,
            history_days=settings.free_history_days,
            comparison=base.comparison,
            activity_charts=base.activity_charts,
            export=base.export,
            alerts=base.alerts,
        )
    return PlanLimits(
        plan=Plan.PRO,
        max_channels=settings.pro_max_channels,
        history_days=settings.pro_history_days,
        comparison=base.comparison,
        activity_charts=base.activity_charts,
        export=base.export,
        alerts=base.alerts,
    )
