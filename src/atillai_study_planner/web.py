"""Built-in web UI (stdlib ``http.server`` only): Persian RTL, white/orange."""
from __future__ import annotations

import html
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .fa import fa_digits, fa_number, jalali_str, parse_int
from .storage import Store

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:Tahoma,'Segoe UI',system-ui,sans-serif;
background:#fff7ed;color:#1f2937;direction:rtl}
header{background:linear-gradient(135deg,#f97316,#ea580c);color:#fff;padding:28px 20px}
header h1{margin:0;font-size:28px}header p{margin:6px 0 0;opacity:.92}
main{max-width:1080px;margin:0 auto;padding:20px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.card{background:#fff;border:1px solid #fed7aa;border-radius:16px;padding:16px;
box-shadow:0 2px 10px rgba(249,115,22,.08)}
.stat b{font-size:30px;color:#ea580c;display:block}
h2{color:#9a3412;margin:26px 0 12px}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden}
th,td{padding:10px 12px;border-bottom:1px solid #ffedd5;text-align:right}
th{background:#fff7ed;color:#9a3412}
form.inline{display:flex;flex-wrap:wrap;gap:8px;align-items:end}
label{display:flex;flex-direction:column;gap:4px;font-size:13px;color:#7c2d12}
input,select,textarea{padding:9px 11px;border:1px solid #fdba74;border-radius:10px;
font-family:inherit;background:#fff}
button{background:#f97316;color:#fff;border:0;border-radius:10px;padding:10px 18px;
font-family:inherit;cursor:pointer;font-weight:bold}button:hover{background:#ea580c}
.badge{display:inline-block;background:#ffedd5;color:#9a3412;border-radius:999px;
padding:2px 10px;font-size:12px}
.dot{display:inline-block;width:12px;height:12px;border-radius:50%;margin-left:6px}
footer{text-align:center;color:#9a3412;padding:24px;font-size:13px}
.empty{color:#6b7280;background:#fff;border:1px dashed #fdba74;border-radius:12px;padding:16px}
"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def render_dashboard(store: Store, minutes: int = 120) -> str:
    today = date.today()
    stats = store.stats(today)
    subjects = store.list_subjects()
    due = store.due_cards(today)
    plan = store.daily_plan(minutes, today)
    retention = (
        f"{fa_number(stats.retention_pct, 1)}٪" if stats.retention_pct is not None else "—"
    )
    next_exam = (
        f"{_esc(stats.next_exam.name)} — {fa_digits(stats.next_exam.days_to_exam(today))} روز دیگر"
        if stats.next_exam
        else "ثبت نشده"
    )
    subject_options = "".join(
        f'<option value="{s.id}">{_esc(s.name)}</option>' for s in subjects
    )
    subject_rows = "".join(
        "<tr>"
        f'<td><span class="dot" style="background:{_esc(s.color)}"></span>{_esc(s.name)}</td>'
        f"<td>{jalali_str(s.exam_date) if s.exam_date else '—'}</td>"
        f"<td>{fa_digits(s.days_to_exam(today)) + ' روز' if s.days_to_exam(today) is not None else '—'}</td>"
        "</tr>"
        for s in subjects
    ) or '<tr><td colspan="3">هنوز درسی ثبت نشده است.</td></tr>'
    plan_rows = "".join(
        f"<tr><td>{_esc(b.name)}</td><td>{fa_digits(b.minutes)} دقیقه</td>"
        f"<td>{fa_digits(b.due_cards)}</td><td>{_esc(b.reason)}</td></tr>"
        for b in plan
    ) or '<tr><td colspan="4">برای ساخت برنامه، اول درس اضافه کنید.</td></tr>'
    due_rows = "".join(
        f"<tr><td>{_esc(c.subject_name)}</td><td>{_esc(c.front)}</td>"
        f"<td>{_esc(c.back)}</td><td>{jalali_str(c.due_date)}</td>"
        f'<td><form method="post" action="/review" class="inline">'
        f'<input type="hidden" name="card_id" value="{c.id}">'
        '<select name="quality">'
        + "".join(
            f'<option value="{q}">{fa_digits(q)}</option>' for q in range(6)
        )
        + '</select><button type="submit">ثبت مرور</button></form></td></tr>'
        for c in due
    ) or '<tr><td colspan="5">🎉 هیچ کارتی سررسید نشده است.</td></tr>'

    return f"""<!DOCTYPE html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>برنامه‌ریز مطالعه هوشمند | AtillAI</title><style>{CSS}</style></head>
<body>
<header><h1>📚 برنامه‌ریز مطالعه هوشمند</h1>
<p>امروز: {jalali_str(today)} — مرور فاصله‌دار SM-2 و برنامه روزانه بر اساس نزدیکی امتحان</p></header>
<main>
<section class="grid">
<div class="card stat"><b>{fa_digits(stats.subjects)}</b>درس</div>
<div class="card stat"><b>{fa_digits(stats.cards)}</b>کارت مرور</div>
<div class="card stat"><b>{fa_digits(stats.due_today)}</b>کارت سررسیدشده امروز</div>
<div class="card stat"><b>{retention}</b>نرخ یادآوری</div>
<div class="card stat"><b>{fa_digits(stats.minutes_last_7_days)}</b>دقیقه مطالعه در ۷ روز گذشته</div>
<div class="card stat"><b>{fa_digits(stats.study_streak_days)}</b>روز پیاپی مطالعه</div>
</section>
<p>نزدیک‌ترین امتحان: <span class="badge">{next_exam}</span></p>

<h2>🗓️ برنامه امروز ({fa_digits(minutes)} دقیقه)</h2>
<table><tr><th>درس</th><th>زمان پیشنهادی</th><th>کارت سررسیدشده</th><th>دلیل اولویت</th></tr>
{plan_rows}</table>

<h2>🔁 کارت‌های سررسیدشده (نمره یادآوری ۰ تا ۵)</h2>
<table><tr><th>درس</th><th>روی کارت</th><th>پشت کارت</th><th>سررسید</th><th>مرور</th></tr>
{due_rows}</table>

<h2>📖 درس‌ها و تاریخ امتحان</h2>
<table><tr><th>درس</th><th>تاریخ امتحان</th><th>زمان باقی‌مانده</th></tr>{subject_rows}</table>

<div class="grid" style="margin-top:20px">
<section class="card"><h2>افزودن درس</h2>
<form method="post" action="/subjects" class="inline">
<label>نام درس<input name="name" required placeholder="مثلاً فیزیک"></label>
<label>تاریخ امتحان (میلادی)<input type="date" name="exam_date"></label>
<label>رنگ<input type="color" name="color" value="#f97316"></label>
<button type="submit">افزودن</button></form></section>

<section class="card"><h2>افزودن کارت مرور</h2>
<form method="post" action="/cards" class="inline">
<label>درس<select name="subject_id">{subject_options}</select></label>
<label>روی کارت<input name="front" required></label>
<label>پشت کارت<input name="back" required></label>
<button type="submit">افزودن کارت</button></form></section>

<section class="card"><h2>ثبت جلسه مطالعه</h2>
<form method="post" action="/sessions" class="inline">
<label>درس<select name="subject_id">{subject_options}</select></label>
<label>مدت (دقیقه)<input name="minutes" required inputmode="numeric" placeholder="۴۵"></label>
<button type="submit">ثبت</button></form></section>
</div>
</main>
<footer>ساخته‌شده با ❤️ توسط <a href="https://atillai.ir">AtillAI</a> — نسخه متن‌باز، الگوریتم SM-2</footer>
</body></html>"""


def make_handler(store: Store) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:  # keep console quiet
            pass

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path not in ("/", "/index.html"):
                self.send_error(404)
                return
            minutes = 120
            raw = parse_qs(parsed.query).get("minutes", [""])[0]
            if raw:
                try:
                    minutes = max(5, min(parse_int(raw), 1440))
                except ValueError:
                    pass
            body = render_dashboard(store, minutes).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            form = {
                k: v[0]
                for k, v in parse_qs(self.rfile.read(length).decode("utf-8")).items()
            }
            try:
                if self.path == "/subjects":
                    exam = form.get("exam_date") or None
                    store.add_subject(
                        form["name"],
                        date.fromisoformat(exam) if exam else None,
                        form.get("color") or "#f97316",
                    )
                elif self.path == "/cards":
                    store.add_card(
                        parse_int(form["subject_id"]), form["front"], form["back"]
                    )
                elif self.path == "/review":
                    store.record_review(
                        parse_int(form["card_id"]), parse_int(form["quality"])
                    )
                elif self.path == "/sessions":
                    store.log_session(
                        parse_int(form["minutes"]),
                        parse_int(form["subject_id"]) if form.get("subject_id") else None,
                    )
                else:
                    self.send_error(404)
                    return
            except (KeyError, ValueError) as exc:
                body = f"خطا: {html.escape(str(exc))}".encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

    return Handler


def serve(store: Store, host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), make_handler(store))
    print(f"برنامه‌ریز مطالعه در http://{host}:{port} در حال اجراست (Ctrl+C برای توقف)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
