import threading
import urllib.parse
import urllib.request
from datetime import date, timedelta
from http.server import ThreadingHTTPServer

import pytest

from atillai_study_planner.cli import main
from atillai_study_planner.storage import Store
from atillai_study_planner.web import make_handler, render_dashboard

TODAY = date(2026, 12, 11)


@pytest.fixture()
def store():
    with Store(":memory:") as s:
        yield s


def test_subject_card_review_flow(store):
    sid = store.add_subject("ریاضی", TODAY + timedelta(days=9))
    cid = store.add_card(sid, "مشتق sin(x)؟", "cos(x)")
    assert [c.id for c in store.due_cards(TODAY)] == [cid]
    reviewed = store.record_review(cid, 5, reviewed_on=TODAY)
    assert reviewed.due_date == TODAY + timedelta(days=1)
    assert store.due_cards(TODAY) == []
    assert store.stats(TODAY).retention_pct == 100.0


def test_validation_errors(store):
    with pytest.raises(ValueError):
        store.add_subject("  ")
    with pytest.raises(ValueError):
        store.add_card(999, "پرسش", "پاسخ")
    with pytest.raises(ValueError):
        store.log_session(0)


def test_stats_streak_and_plan(store):
    store.seed_demo(TODAY)
    stats = store.stats(TODAY)
    assert stats.subjects == 3
    assert stats.cards == 6
    assert stats.study_streak_days == 3
    assert stats.minutes_last_7_days == 135
    assert stats.next_exam.name == "زبان انگلیسی"
    plan = store.daily_plan(120, TODAY)
    assert plan[0].name == "زبان انگلیسی"  # nearest exam first
    assert sum(b.minutes for b in plan) <= 120


def test_seed_demo_is_idempotent(store):
    store.seed_demo(TODAY)
    store.seed_demo(TODAY)
    assert store.stats(TODAY).subjects == 3


def test_dashboard_html_is_rtl_persian(store):
    store.seed_demo()
    page = render_dashboard(store)
    assert 'dir="rtl"' in page
    assert "برنامه‌ریز مطالعه هوشمند" in page
    assert "ریاضی" in page


def test_web_server_get_and_post(store):
    store.seed_demo()
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(store))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urllib.request.urlopen(base + "/") as response:
            assert response.status == 200
            assert "برنامه‌ریز مطالعه" in response.read().decode("utf-8")
        data = urllib.parse.urlencode({"name": "فیزیک", "exam_date": ""}).encode()
        request = urllib.request.Request(base + "/subjects", data=data, method="POST")
        with urllib.request.urlopen(request) as response:  # follows 303 to /
            assert response.status == 200
        assert any(s.name == "فیزیک" for s in store.list_subjects())
    finally:
        server.shutdown()
        server.server_close()


def test_cli_demo_plan_stats(tmp_path, capsys):
    db = str(tmp_path / "study.db")
    assert main(["--db", db, "demo"]) == 0
    assert main(["--db", db, "plan", "--minutes", "90"]) == 0
    out = capsys.readouterr().out
    assert "زبان انگلیسی" in out
    assert main(["--db", db, "stats"]) == 0
    assert main(["--db", db, "add-subject", "شیمی", "--exam", "2027-01-15"]) == 0
    assert main(["--db", db, "due"]) == 0
