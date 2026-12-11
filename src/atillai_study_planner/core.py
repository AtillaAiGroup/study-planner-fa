"""Core logic: SM-2 spaced repetition and rule-based daily planning.

Honest labelling: this is the classic SM-2 algorithm (Wozniak, 1987) plus a
transparent priority rule for allocating study minutes. There is no machine
learning and no "AI" model in this package.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .fa import fa_digits

MIN_EASE = 1.3
DEFAULT_EASE = 2.5


@dataclass(frozen=True)
class Sm2State:
    ease: float = DEFAULT_EASE
    interval_days: int = 0
    repetitions: int = 0

    def due_date(self, reviewed_on: date) -> date:
        return reviewed_on + timedelta(days=max(self.interval_days, 1))


def sm2_update(state: Sm2State, quality: int) -> Sm2State:
    """Apply one SM-2 review. ``quality`` is recall quality 0 (blank) … 5 (perfect)."""
    if not 0 <= quality <= 5:
        raise ValueError("quality must be between 0 and 5")
    ease = state.ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    ease = max(MIN_EASE, round(ease, 4))
    if quality < 3:
        return Sm2State(ease=ease, interval_days=1, repetitions=0)
    reps = state.repetitions + 1
    if reps == 1:
        interval = 1
    elif reps == 2:
        interval = 6
    else:
        interval = max(1, round(state.interval_days * ease))
    return Sm2State(ease=ease, interval_days=interval, repetitions=reps)


@dataclass(frozen=True)
class SubjectLoad:
    """Inputs for one subject when building today's plan."""

    subject_id: int
    name: str
    exam_date: date | None
    due_cards: int
    total_cards: int


@dataclass(frozen=True)
class PlanBlock:
    subject_id: int
    name: str
    minutes: int
    due_cards: int
    days_to_exam: int | None
    reason: str


def subject_weight(load: SubjectLoad, today: date) -> float:
    """Priority weight: exam proximity dominates, due reviews add pressure.

    Exams in the past get weight 0 (nothing left to prepare for).
    """
    if load.exam_date is not None:
        days = (load.exam_date - today).days
        if days < 0:
            return 0.0
        urgency = 10.0 / (days + 1)  # exam today -> 10, in 9 days -> 1
    else:
        urgency = 0.5
    return urgency + min(load.due_cards, 50) * 0.1 + 0.1


def build_daily_plan(
    loads: list[SubjectLoad], today: date, available_minutes: int
) -> list[PlanBlock]:
    """Allocate ``available_minutes`` across subjects by priority weight.

    Blocks are rounded to 5-minute steps, never exceed the budget, and are
    returned most-urgent first. Subjects with zero weight are skipped.
    """
    if available_minutes <= 0:
        return []
    weighted = [(load, subject_weight(load, today)) for load in loads]
    weighted = [(load, w) for load, w in weighted if w > 0]
    if not weighted:
        return []
    total_w = sum(w for _, w in weighted)
    blocks: list[PlanBlock] = []
    allocated = 0
    for load, w in sorted(weighted, key=lambda pair: -pair[1]):
        share = available_minutes * w / total_w
        minutes = max(5, int(round(share / 5.0)) * 5)
        minutes = min(minutes, available_minutes - allocated)
        if minutes <= 0:
            continue
        allocated += minutes
        days = (load.exam_date - today).days if load.exam_date else None
        reasons = []
        if days is not None:
            reasons.append(
                "امتحان امروز است" if days == 0 else f"{fa_digits(days)} روز تا امتحان"
            )
        if load.due_cards:
            reasons.append(f"{fa_digits(load.due_cards)} کارت سررسیدشده")
        blocks.append(
            PlanBlock(
                subject_id=load.subject_id,
                name=load.name,
                minutes=minutes,
                due_cards=load.due_cards,
                days_to_exam=days,
                reason="؛ ".join(reasons) or "مرور عمومی",
            )
        )
        if allocated >= available_minutes:
            break
    return blocks
