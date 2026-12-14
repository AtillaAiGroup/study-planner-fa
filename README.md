# 📚 برنامه‌ریز مطالعه هوشمند — AtillAI Study Planner

![محیط اپ](docs/screenshot.png)

![Demo subjects: exam countdown and daily plan](docs/assets/results.svg)

![Architecture](docs/assets/architecture.svg)

*Charts are computed from the built-in demo seed (`atillai-study demo`), not
real study data. Regenerate with `python3 scripts/make_visuals.py`.*

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-orange.svg)](pyproject.toml)
[![Persian RTL](https://img.shields.io/badge/UI-Persian%20RTL-f97316.svg)](#فارسی)

A practical, **Persian-first study planner** that actually runs: subjects with
exam countdowns (Jalali dates), SM-2 spaced-repetition flashcards, a
rule-based daily study plan that prioritises the nearest exam and due
reviews, and progress stats — all in a beautiful white/orange RTL web UI and
a friendly CLI. Pure Python standard library, SQLite storage, **zero
dependencies**.

> **Honest labelling:** the scheduling is the classic **SM-2 algorithm**
> (Wozniak, 1987) and the daily plan is a transparent priority rule
> (exam proximity + due cards). There is no machine-learning model and no
> fake "AI" claim — «هوشمند» here means sensible, explainable automation.

## Quickstart

```bash
pip install atillai-study-planner   # or: pip install .  from a clone
atillai-study demo                  # seed sample subjects & cards
atillai-study serve                 # open http://127.0.0.1:8000
```

From source:

```bash
git clone https://github.com/AtillaAiGroup/study-planner-fa.git
cd study-planner-fa
pip install -e ".[dev]"
pytest -q
```

Docker:

```bash
docker build -t atillai-study .
docker run -p 8000:8000 -v study-data:/data atillai-study
```

## Features

- **Subjects & exam dates** — countdown in days, dates shown in Jalali
  (e.g. «۲۰ آذر ۱۴۰۵»), colour tags.
- **SM-2 flashcards** — grade recall 0–5; ease factor, intervals
  (1 → 6 → ×ease) and due dates handled exactly per SM-2.
- **Daily plan generation** — allocate your available minutes across
  subjects by exam proximity and due-review pressure, with a plain-language
  reason for every block («۴ روز تا امتحان؛ ۱۰ کارت سررسیدشده»).
- **Progress stats** — retention rate, minutes studied in the last 7 days,
  study streak, next exam.
- **Persian everywhere** — RTL UI, Persian digits, inputs accept Persian /
  Arabic / ASCII digits (`۴۵`, `٤٥`, `45`).
- **CLI + web UI** — every feature works from the terminal too.
- **SQLite storage** — one file (`study-planner.db`, or `$ATILLAI_STUDY_DB`).

## CLI

```bash
atillai-study add-subject "فیزیک" --exam 2027-01-15
atillai-study add-card 1 "قانون دوم نیوتن؟" "F = ma"
atillai-study due                 # cards due today
atillai-study review 1 5          # grade card 1 with quality 5
atillai-study log ۴۵ --subject 1  # log a 45-minute session (Persian digits OK)
atillai-study plan --minutes 120  # today's plan
atillai-study stats
atillai-study serve --port 8000
```

## How the daily plan works

Each subject gets a weight: `10 / (days_to_exam + 1)` plus `0.1` per due card
(capped). Your minutes are split proportionally in 5-minute blocks, most
urgent first; past exams are excluded. Simple, deterministic, testable —
see `src/atillai_study_planner/core.py`.

## Roadmap

- [ ] Import/export cards (CSV / Anki TSV)
- [ ] Weekly calendar view and exam-week mode
- [ ] Optional FSRS scheduler alongside SM-2
- [ ] Multi-user accounts and sync (production version)

## Production version

Need a hosted, multi-user version for your school, institute or team —
custom branding, student dashboards, reminders and support? The production
service is built and maintained by **AtillAI**: <https://atillai.ir>
(info@atillai.ir).

## License

MIT — see [LICENSE](LICENSE).

---

## فارسی

**برنامه‌ریز مطالعه هوشمند** یک اپ کاربردی فارسی‌محور است: درس‌ها و تاریخ
امتحان با شمارش معکوس و تاریخ جلالی، کارت‌های مرور با الگوریتم **SM-2**
(مرور فاصله‌دار)، ساخت **برنامه روزانه** بر اساس نزدیکی امتحان و کارت‌های
سررسیدشده، و آمار پیشرفت (نرخ یادآوری، دقیقه‌های مطالعه، روزهای پیاپی).
رابط وب راست‌چین سفید/نارنجی و خط فرمان فارسی دارد، با پایتون خالص و
SQLite کار می‌کند و **هیچ وابستگی خارجی ندارد**.

```bash
pip install atillai-study-planner
atillai-study demo    # داده نمونه
atillai-study serve   # http://127.0.0.1:8000
```

شفافیت: منطق برنامه‌ریزی «قاعده‌محور» و الگوریتم مرور SM-2 کلاسیک است؛
مدل یادگیری ماشین یا ادعای هوش مصنوعی غیرواقعی در کار نیست.

نسخه تولیدی و سازمانی (چندکاربره، داشبورد دانش‌آموز، یادآوری و پشتیبانی)
توسط **AtillAI** ارائه می‌شود: <https://atillai.ir>
