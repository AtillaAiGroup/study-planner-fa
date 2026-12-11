"""Command-line interface: ``atillai-study``."""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date

from . import __version__
from .fa import fa_digits, jalali_str, parse_int
from .storage import Store
from .web import serve


def _default_db() -> str:
    return os.environ.get("ATILLAI_STUDY_DB", "study-planner.db")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="atillai-study",
        description="برنامه‌ریز مطالعه هوشمند — SM-2 spaced repetition study planner (Persian-first).",
    )
    parser.add_argument("--db", default=_default_db(), help="مسیر فایل SQLite")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("serve", help="اجرای رابط وب فارسی")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)

    sub.add_parser("demo", help="پر کردن دیتابیس خالی با داده نمونه")

    p = sub.add_parser("add-subject", help="افزودن درس")
    p.add_argument("name")
    p.add_argument("--exam", help="تاریخ امتحان میلادی YYYY-MM-DD")
    p.add_argument("--color", default="#f97316")

    sub.add_parser("list-subjects", help="فهرست درس‌ها")

    p = sub.add_parser("add-card", help="افزودن کارت مرور")
    p.add_argument("subject_id", type=int)
    p.add_argument("front")
    p.add_argument("back")

    sub.add_parser("due", help="کارت‌های سررسیدشده امروز")

    p = sub.add_parser("review", help="ثبت مرور کارت با نمره ۰ تا ۵")
    p.add_argument("card_id", type=int)
    p.add_argument("quality", type=int)

    p = sub.add_parser("log", help="ثبت جلسه مطالعه (دقیقه)")
    p.add_argument("minutes")
    p.add_argument("--subject", type=int)

    p = sub.add_parser("plan", help="برنامه مطالعه امروز")
    p.add_argument("--minutes", type=int, default=120)

    sub.add_parser("stats", help="آمار پیشرفت")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = Store(args.db)
    try:
        if args.command == "serve":
            serve(store, args.host, args.port)
        elif args.command == "demo":
            store.seed_demo()
            print("داده نمونه ثبت شد. حالا اجرا کنید: atillai-study serve")
        elif args.command == "add-subject":
            exam = date.fromisoformat(args.exam) if args.exam else None
            sid = store.add_subject(args.name, exam, args.color)
            print(f"درس «{args.name}» با شناسه {fa_digits(sid)} ثبت شد.")
        elif args.command == "list-subjects":
            today = date.today()
            for s in store.list_subjects():
                exam = jalali_str(s.exam_date) if s.exam_date else "بدون تاریخ امتحان"
                left = s.days_to_exam(today)
                suffix = f" ({fa_digits(left)} روز مانده)" if left is not None else ""
                print(f"{fa_digits(s.id)}. {s.name} — {exam}{suffix}")
        elif args.command == "add-card":
            cid = store.add_card(args.subject_id, args.front, args.back)
            print(f"کارت با شناسه {fa_digits(cid)} ثبت شد.")
        elif args.command == "due":
            cards = store.due_cards()
            if not cards:
                print("🎉 هیچ کارتی سررسید نشده است.")
            for c in cards:
                print(f"{fa_digits(c.id)}. [{c.subject_name}] {c.front} ← {c.back}")
        elif args.command == "review":
            card = store.record_review(args.card_id, args.quality)
            print(
                f"مرور ثبت شد؛ مرور بعدی: {jalali_str(card.due_date)} "
                f"(فاصله {fa_digits(card.interval_days)} روز)"
            )
        elif args.command == "log":
            store.log_session(parse_int(args.minutes), args.subject)
            print("جلسه مطالعه ثبت شد. آفرین! 💪")
        elif args.command == "plan":
            plan = store.daily_plan(args.minutes)
            if not plan:
                print("اول یک درس اضافه کنید: atillai-study add-subject «ریاضی»")
            for block in plan:
                print(
                    f"• {block.name}: {fa_digits(block.minutes)} دقیقه — {block.reason}"
                )
        elif args.command == "stats":
            st = store.stats()
            retention = (
                f"{fa_digits(st.retention_pct)}٪" if st.retention_pct is not None else "—"
            )
            print(f"درس‌ها: {fa_digits(st.subjects)} | کارت‌ها: {fa_digits(st.cards)}")
            print(f"سررسیدشده امروز: {fa_digits(st.due_today)} | مرورها: {fa_digits(st.reviews_total)}")
            print(f"نرخ یادآوری: {retention} | مطالعه ۷ روز گذشته: {fa_digits(st.minutes_last_7_days)} دقیقه")
            print(f"پیاپی مطالعه: {fa_digits(st.study_streak_days)} روز")
    except ValueError as exc:
        print(f"خطا: {exc}", file=sys.stderr)
        return 2
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
