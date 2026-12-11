from datetime import date, timedelta

import pytest

from atillai_study_planner.core import (
    Sm2State,
    SubjectLoad,
    build_daily_plan,
    sm2_update,
    subject_weight,
)

TODAY = date(2026, 12, 11)


def test_sm2_first_reviews_intervals():
    state = sm2_update(Sm2State(), 5)
    assert (state.repetitions, state.interval_days) == (1, 1)
    state = sm2_update(state, 5)
    assert (state.repetitions, state.interval_days) == (2, 6)
    state = sm2_update(state, 5)
    assert state.repetitions == 3
    assert state.interval_days == round(6 * state.ease)


def test_sm2_failure_resets_repetitions():
    state = Sm2State(ease=2.5, interval_days=30, repetitions=4)
    state = sm2_update(state, 1)
    assert state.repetitions == 0
    assert state.interval_days == 1


def test_sm2_ease_floor_and_quality_validation():
    state = Sm2State(ease=1.3, interval_days=1, repetitions=0)
    assert sm2_update(state, 0).ease == 1.3
    with pytest.raises(ValueError):
        sm2_update(state, 6)


def test_subject_weight_exam_proximity_and_past_exam():
    soon = SubjectLoad(1, "الف", TODAY + timedelta(days=1), 0, 0)
    later = SubjectLoad(2, "ب", TODAY + timedelta(days=30), 0, 0)
    past = SubjectLoad(3, "ج", TODAY - timedelta(days=1), 10, 10)
    assert subject_weight(soon, TODAY) > subject_weight(later, TODAY)
    assert subject_weight(past, TODAY) == 0.0


def test_daily_plan_budget_and_priority():
    loads = [
        SubjectLoad(1, "زبان", TODAY + timedelta(days=2), due_cards=10, total_cards=20),
        SubjectLoad(2, "زیست", TODAY + timedelta(days=40), due_cards=0, total_cards=20),
        SubjectLoad(3, "گذشته", TODAY - timedelta(days=3), due_cards=5, total_cards=5),
    ]
    plan = build_daily_plan(loads, TODAY, available_minutes=120)
    assert [b.name for b in plan] == ["زبان", "زیست"]
    assert sum(b.minutes for b in plan) <= 120
    assert plan[0].minutes > plan[1].minutes
    assert plan[0].days_to_exam == 2
    assert "کارت سررسیدشده" in plan[0].reason


def test_daily_plan_empty_cases():
    assert build_daily_plan([], TODAY, 120) == []
    loads = [SubjectLoad(1, "الف", None, 0, 0)]
    assert build_daily_plan(loads, TODAY, 0) == []
