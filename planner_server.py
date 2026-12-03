"""Study Planner - local web server (Python standard library only).

Run:    python3 planner_server.py
Then open the address it prints (usually http://localhost:8000).
Tasks are stored in tasks.csv next to this file. Old 5-column files still
work; a "done" column is added the first time you save.
"""
import csv
import json
import os
import sys
import webbrowser
from datetime import datetime, date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(BASE, "tasks.csv")
FIELDS = ["subject", "name", "deadline", "hours", "difficulty", "done"]


# ---------- storage ----------
def save_tasks(tasks):
    with open(FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(tasks)


def load_tasks():
    if not os.path.exists(FILE):
        return []
    with open(FILE, newline="", encoding="utf-8") as f:
        tasks = list(csv.DictReader(f))
    for t in tasks:
        t["hours"] = float(t["hours"])
        t["difficulty"] = int(t["difficulty"])
        t["done"] = str(t.get("done") or "").strip().lower() in ("true", "1", "yes")
    return tasks


# ---------- priority: (difficulty * hours) / days_left ----------
def days_left(task):
    deadline = datetime.strptime(task["deadline"], "%Y-%m-%d").date()
    return (deadline - date.today()).days


def priority_score(task):
    return (task["difficulty"] * task["hours"]) / max(days_left(task), 1)


def ranked_tasks():
    tasks = load_tasks()
    for i, t in enumerate(tasks):
        t["id"] = i  # row position in the CSV
        t["days_left"] = days_left(t)
        t["score"] = round(priority_score(t), 2)
    return sorted(tasks, key=lambda t: t["score"], reverse=True)


# ---------- validation (same rules as the original input prompts) ----------
def validate(data):
    subject = str(data.get("subject", "")).strip()
    name = str(data.get("name", "")).strip()
    if not subject or not name:
        return None, "Subject and task name are required."
    deadline = str(data.get("deadline", "")).strip()
    try:
        datetime.strptime(deadline, "%Y-%m-%d")
    except ValueError:
        return None, "Deadline must be a valid date."
    try:
        hours = float(data.get("hours"))
        if hours <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return None, "Hours must be a number above 0."
    try:
        difficulty = int(data.get("difficulty"))
        if not 1 <= difficulty <= 5:
            raise ValueError
    except (TypeError, ValueError):
        return None, "Difficulty must be a whole number from 1 to 5."
    done = data.get("done", False)
    if isinstance(done, str):
        done = done.strip().lower() in ("true", "1", "yes")
    return {"subject": subject, "name": name, "deadline": deadline,
            "hours": hours, "difficulty": difficulty, "done": bool(done)}, None


PAGE = r'''<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Study Planner</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%234f46e5'/%3E%3Cpath d='M9 17l5 5 9-11' fill='none' stroke='white' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E">
<script>
(function () {
  var t = null;
  try { t = localStorage.getItem('sp-theme'); } catch (e) {}
  if (!t) t = window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  document.documentElement.setAttribute('data-theme', t);
})();
</script>
<style>
:root {
  --bg: #f4f5f9; --surface: #ffffff; --surface-2: #f7f8fc; --text: #121726; --muted: #667085;
  --border: #e6e8f0; --accent: #4f46e5; --accent-fg: #ffffff; --accent-soft: #eef0ff;
  --ring: rgba(79, 70, 229, .35);
  --crit: #dc2626; --high: #ea580c; --med: #ca8a04; --low: #16a34a;
  --shadow: 0 1px 2px rgba(16, 24, 40, .05), 0 1px 3px rgba(16, 24, 40, .06);
  --shadow-lg: 0 24px 60px rgba(16, 24, 40, .22);
  --chip-l: 38%; --radius: 14px;
  color-scheme: light;
}
:root[data-theme="dark"] {
  --bg: #0b0d14; --surface: #141824; --surface-2: #10131d; --text: #e9ecf5; --muted: #8c94ab;
  --border: #232839; --accent: #818cf8; --accent-fg: #0b0d14; --accent-soft: #222650;
  --ring: rgba(129, 140, 248, .45);
  --crit: #f87171; --high: #fb923c; --med: #facc15; --low: #4ade80;
  --shadow: none; --shadow-lg: 0 24px 60px rgba(0, 0, 0, .6); --chip-l: 72%;
  color-scheme: dark;
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, "Helvetica Neue", Arial, sans-serif;
  -webkit-font-smoothing: antialiased; }
button, input, select { font: inherit; color: inherit; }
button { cursor: pointer; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
.i { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2;
  stroke-linecap: round; stroke-linejoin: round; flex: none; }

/* ---------- layout ---------- */
.app { display: grid; grid-template-columns: 264px minmax(0, 1fr); min-height: 100vh; }
.sidebar { position: sticky; top: 0; height: 100vh; overflow-y: auto; background: var(--surface);
  border-right: 1px solid var(--border); padding: 20px 14px; display: flex; flex-direction: column; gap: 2px; z-index: 30; }
.brand { display: flex; align-items: center; gap: 11px; padding: 2px 8px 18px; }
.logo { width: 38px; height: 38px; border-radius: 11px; display: grid; place-items: center; color: #fff;
  background: linear-gradient(135deg, #6366f1, #8b5cf6); box-shadow: 0 4px 12px rgba(99, 102, 241, .35); }
.brand b { display: block; font-size: 16px; letter-spacing: -.01em; line-height: 1.2; }
.brand small { color: var(--muted); font-size: 12px; }
.nav-label { font-size: 11px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase;
  color: var(--muted); padding: 16px 10px 6px; }
.nav-item { display: flex; align-items: center; gap: 10px; width: 100%; padding: 9px 10px; border: 0;
  background: none; border-radius: 9px; font-size: 14px; text-align: left; text-decoration: none; color: var(--text); }
.nav-item:hover { background: var(--surface-2); }
.nav-item.active { background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.nav-item .count { margin-left: auto; font-size: 12px; font-weight: 500; color: var(--muted);
  background: var(--surface-2); padding: 0 8px; border-radius: 999px; min-width: 24px; text-align: center; }
.nav-item.active .count { background: var(--surface); color: var(--accent); }
.nav-item.alert .count { background: color-mix(in srgb, var(--crit) 14%, transparent); color: var(--crit); }
.dot { width: 9px; height: 9px; border-radius: 50%; background: hsl(var(--h) 70% 52%); flex: none; margin: 0 4.5px; }
.side-foot { margin-top: auto; padding-top: 16px; }
.formula { background: var(--surface-2); border: 1px solid var(--border); border-radius: 12px; padding: 12px 13px;
  font-size: 12.5px; color: var(--muted); margin-top: 10px; }
.formula b { color: var(--text); display: block; margin-bottom: 2px; font-size: 13px; }

.topbar { position: sticky; top: 0; z-index: 20; display: flex; align-items: center; gap: 10px; padding: 14px 28px;
  background: color-mix(in srgb, var(--bg) 82%, transparent); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
  border-bottom: 1px solid transparent; }
.search { position: relative; flex: 1; max-width: 460px; }
.search .i { position: absolute; left: 12px; top: 50%; transform: translateY(-50%); color: var(--muted); pointer-events: none; }
.search input { width: 100%; padding: 9px 44px 9px 38px; border-radius: 10px; border: 1px solid var(--border);
  background: var(--surface); box-shadow: var(--shadow); }
.search input::placeholder { color: var(--muted); }
.search kbd { position: absolute; right: 10px; top: 50%; transform: translateY(-50%); font: 600 11px/1 inherit;
  color: var(--muted); border: 1px solid var(--border); border-radius: 5px; padding: 3px 6px; background: var(--surface-2); }
.spacer { flex: 1; }
.btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px; padding: 9px 15px; border-radius: 10px;
  border: 1px solid var(--border); background: var(--surface); font-weight: 600; font-size: 14px; box-shadow: var(--shadow); }
.btn:hover { border-color: var(--accent); }
.btn-primary { background: var(--accent); color: var(--accent-fg); border-color: transparent; }
.btn-primary:hover { filter: brightness(1.08); border-color: transparent; }
.icon-btn { display: inline-grid; place-items: center; width: 36px; height: 36px; border-radius: 9px; border: 1px solid transparent;
  background: none; color: var(--muted); }
.icon-btn:hover { background: var(--surface-2); color: var(--text); }
.icon-btn.danger:hover { color: var(--crit); background: color-mix(in srgb, var(--crit) 10%, transparent); }
.bordered { border-color: var(--border); background: var(--surface); box-shadow: var(--shadow); }
.i-sun { display: none; }
:root[data-theme="dark"] .i-sun { display: block; }
:root[data-theme="dark"] .i-moon { display: none; }
#menu-btn { display: none; }

.page { padding: 8px 28px 56px; max-width: 1280px; }
.page-head { margin: 6px 0 20px; }
.page-head h1 { margin: 0; font-size: 26px; letter-spacing: -.02em; }
.page-head p { margin: 2px 0 0; color: var(--muted); }

.card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); }
.card-h { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 20px 0; }
.card-h h2 { margin: 0; font-size: 15px; letter-spacing: -.005em; }
.card-h small { color: var(--muted); font-size: 12.5px; }
.card-b { padding: 14px 20px 20px; }

.stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 16px; }
.stat { padding: 16px 18px; display: flex; align-items: flex-start; gap: 14px; }
.stat .ico { width: 40px; height: 40px; border-radius: 11px; display: grid; place-items: center; flex: none;
  background: color-mix(in srgb, var(--c, var(--accent)) 14%, transparent); color: var(--c, var(--accent)); }
.stat .lbl { color: var(--muted); font-size: 13px; }
.stat .num { font-size: 28px; font-weight: 700; letter-spacing: -.02em; line-height: 1.15; }
.stat .sub { color: var(--muted); font-size: 12.5px; }

.insights { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) minmax(0, 1.35fr); gap: 16px; margin-bottom: 24px; }
.next { background: linear-gradient(145deg, #4f46e5, #7c3aed); color: #fff; border: 0; position: relative; overflow: hidden; }
.next::after { content: ""; position: absolute; right: -50px; top: -50px; width: 170px; height: 170px; border-radius: 50%;
  background: rgba(255, 255, 255, .09); }
.next .card-b { position: relative; z-index: 1; display: flex; flex-direction: column; height: 100%; gap: 10px; }
.next .eyebrow { font-size: 12px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; opacity: .8; }
.next h3 { margin: 0; font-size: 21px; line-height: 1.25; letter-spacing: -.015em; }
.next .facts { display: flex; flex-wrap: wrap; gap: 8px 14px; font-size: 13.5px; opacity: .92; }
.next .facts span { display: inline-flex; align-items: center; gap: 6px; }
.next .facts .i { width: 15px; height: 15px; }
.next .acts { margin-top: auto; display: flex; gap: 8px; padding-top: 6px; }
.next .btn { background: #fff; color: #3730a3; border: 0; box-shadow: none; }
.next .btn.alt { background: rgba(255, 255, 255, .16); color: #fff; }
.next .badge-light { background: rgba(255, 255, 255, .18); color: #fff; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }
.next .top-row { display: flex; justify-content: space-between; align-items: center; gap: 10px; }

.wl-row { display: grid; grid-template-columns: minmax(70px, 120px) 1fr auto; gap: 12px; align-items: center; padding: 7px 0; font-size: 14px; }
.wl-row .nm { display: flex; align-items: center; gap: 8px; min-width: 0; }
.wl-row .nm span:last-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wl-row .dot { margin: 0; }
.track { height: 9px; border-radius: 999px; background: var(--surface-2); border: 1px solid var(--border); overflow: hidden; }
.track i { display: block; height: 100%; border-radius: 999px; background: hsl(var(--h) 70% 52%); }
.wl-row .hrs { color: var(--muted); font-variant-numeric: tabular-nums; font-size: 13px; }

.tl { display: grid; grid-template-columns: repeat(15, minmax(0, 1fr)); gap: 4px; align-items: stretch; height: 164px; padding-top: 18px; }
.tl .col { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; min-width: 0; gap: 4px; }
.tl .val { position: absolute; left: 50%; transform: translateX(-50%); font-size: 10.5px; color: var(--muted); white-space: nowrap; font-variant-numeric: tabular-nums; }
.tl .barw { flex: 1; width: 100%; position: relative; }
.tl .barw i { position: absolute; left: 50%; bottom: 0; transform: translateX(-50%); display: block; width: min(100%, 22px);
  border-radius: 6px 6px 3px 3px; background: var(--accent); opacity: .85; min-height: 3px; }
.tl .col.late .barw i { background: var(--crit); opacity: .9; }
.tl .col.none .barw i { background: var(--border); opacity: 1; min-height: 3px; }
.tl .lab { font-size: 10.5px; color: var(--muted); text-align: center; line-height: 1.2; height: 26px; }
.tl .lab b { display: block; font-size: 12px; color: var(--text); font-weight: 600; }
.tl .col.today .lab b { color: var(--accent); }

.list-tools { display: flex; align-items: center; gap: 8px; }
.sel { padding: 7px 28px 7px 11px; border: 1px solid var(--border); border-radius: 9px; background: var(--surface-2); font-size: 13px; }
.thead, .row { display: grid; grid-template-columns: 40px minmax(0, 2.3fr) minmax(0, 1.1fr) minmax(0, .8fr) minmax(0, 1.25fr) 84px;
  gap: 14px; align-items: center; padding: 0 20px; }
.thead { margin-top: 12px; padding-top: 10px; padding-bottom: 10px; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border);
  background: var(--surface-2); font-size: 11.5px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); }
.row { padding-top: 13px; padding-bottom: 13px; border-bottom: 1px solid var(--border); transition: background .15s; }
.row:last-child { border-bottom: 0; border-radius: 0 0 var(--radius) var(--radius); }
.row:hover { background: var(--surface-2); }
.meta-group { display: contents; }
.check { width: 24px; height: 24px; border-radius: 50%; border: 2px solid var(--border); background: var(--surface); display: grid; place-items: center;
  color: transparent; padding: 0; transition: all .15s; }
.check .i { width: 14px; height: 14px; stroke-width: 3; }
.check:hover { border-color: var(--low); color: var(--low); }
.row.done .check { background: var(--low); border-color: var(--low); color: #fff; }
.t-name { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row.done .t-name { text-decoration: line-through; color: var(--muted); }
.row.done .cell:not(.main):not(.actions) { opacity: .55; }
.chip { display: inline-flex; align-items: center; gap: 6px; margin-top: 3px; font-size: 12px; font-weight: 600; padding: 1px 10px; border-radius: 999px;
  color: hsl(var(--h) 65% var(--chip-l)); background: color-mix(in srgb, hsl(var(--h) 70% 50%) 14%, transparent); }
.cell small { display: block; color: var(--muted); font-size: 12.5px; }
.cell .d1 { font-weight: 500; font-size: 14px; }
.late { color: var(--crit) !important; font-weight: 600; }
.soon { color: var(--high) !important; font-weight: 600; }
.dots { display: inline-flex; gap: 3px; vertical-align: middle; margin-right: 4px; }
.dots i { width: 6px; height: 6px; border-radius: 50%; background: var(--border); }
.dots i.on { background: var(--accent); }
.prio { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; }
.badge { font-size: 12px; font-weight: 700; padding: 2px 10px; border-radius: 999px;
  color: var(--c); background: color-mix(in srgb, var(--c) 14%, transparent); }
.badge.crit { --c: var(--crit); } .badge.high { --c: var(--high); } .badge.med { --c: var(--med); } .badge.low { --c: var(--low); }
.badge.done-b { --c: var(--muted); }
.meter-row { display: flex; align-items: center; gap: 8px; width: 100%; }
.meter { flex: 1; height: 6px; border-radius: 999px; background: var(--border); overflow: hidden; max-width: 130px; }
.meter i { display: block; height: 100%; border-radius: 999px; }
.meter i.crit { background: var(--crit); } .meter i.high { background: var(--high); } .meter i.med { background: var(--med); } .meter i.low { background: var(--low); }
.meter-row small { font-variant-numeric: tabular-nums; }
.actions { display: flex; justify-content: flex-end; gap: 2px; }
.empty { text-align: center; padding: 48px 20px 56px; color: var(--muted); }
.empty .art { width: 56px; height: 56px; margin: 0 auto 12px; border-radius: 16px; background: var(--accent-soft); color: var(--accent); display: grid; place-items: center; }
.empty .art .i { width: 26px; height: 26px; }
.empty h3 { margin: 0 0 4px; color: var(--text); font-size: 16px; }
.empty .btn { margin-top: 14px; }

/* ---------- modal ---------- */
dialog { border: 0; padding: 0; border-radius: 18px; background: var(--surface); color: var(--text); width: min(520px, calc(100vw - 24px));
  box-shadow: var(--shadow-lg); }
dialog::backdrop { background: rgba(10, 12, 20, .55); backdrop-filter: blur(3px); }
.m-head { display: flex; justify-content: space-between; align-items: center; padding: 20px 24px 4px; }
.m-head h2 { margin: 0; font-size: 18px; letter-spacing: -.01em; }
form.m-form { padding: 10px 24px 22px; display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.fld { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.fld.full { grid-column: 1 / -1; }
.fld > label, .fld > legend { font-size: 12.5px; font-weight: 600; color: var(--muted); padding: 0; }
fieldset.fld { border: 0; margin: 0; padding: 0; }
.fld input[type=text], .fld input[type=date], .fld input[type=number] { width: 100%; padding: 10px 12px; border-radius: 10px;
  border: 1px solid var(--border); background: var(--surface-2); }
.fld input:focus { outline: 2px solid var(--accent); outline-offset: -1px; background: var(--surface); }
.seg { display: grid; grid-template-columns: repeat(5, 1fr); gap: 6px; }
.seg label { position: relative; }
.seg input { position: absolute; opacity: 0; inset: 0; cursor: pointer; }
.seg span { display: grid; place-items: center; padding: 9px 0; border-radius: 10px; border: 1px solid var(--border); background: var(--surface-2);
  font-weight: 600; transition: all .12s; }
.seg input:checked + span { background: var(--accent); color: var(--accent-fg); border-color: transparent; }
.seg input:focus-visible + span { outline: 2px solid var(--accent); outline-offset: 2px; }
.hint { color: var(--muted); font-size: 12.5px; }
.preview { grid-column: 1 / -1; display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 10px; background: var(--surface-2);
  border: 1px dashed var(--border); font-size: 13.5px; color: var(--muted); }
.form-error { grid-column: 1 / -1; color: var(--crit); font-size: 13.5px; min-height: 0; margin: 0; }
.form-error:empty { display: none; }
.m-foot { grid-column: 1 / -1; display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; }

/* ---------- toast ---------- */
#toasts { position: fixed; right: 20px; bottom: 20px; display: flex; flex-direction: column; gap: 8px; z-index: 100; align-items: flex-end; }
.toast { display: flex; align-items: center; gap: 14px; background: var(--text); color: var(--bg); padding: 11px 14px 11px 16px; border-radius: 12px;
  font-size: 14px; box-shadow: var(--shadow-lg); animation: rise .2s ease; max-width: min(420px, calc(100vw - 40px)); }
.toast button { background: none; border: 0; color: inherit; font-weight: 700; text-decoration: underline; padding: 0; }
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }
.scrim { display: none; }

/* ---------- responsive ---------- */
@media (max-width: 1180px) {
  .insights { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }
  .insights .next { grid-column: 1 / -1; }
  .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 900px) {
  .app { grid-template-columns: minmax(0, 1fr); }
  .sidebar { position: fixed; inset: 0 auto 0 0; width: 272px; transform: translateX(-102%); transition: transform .22s ease; box-shadow: var(--shadow-lg); }
  body.menu-open .sidebar { transform: none; }
  body.menu-open .scrim { display: block; position: fixed; inset: 0; background: rgba(10, 12, 20, .5); z-index: 25; }
  #menu-btn { display: inline-grid; }
  .spacer { display: none; }
  .search { max-width: none; }
  .topbar, .page { padding-left: 16px; padding-right: 16px; }
  .insights { grid-template-columns: minmax(0, 1fr); }
  kbd { display: none; }
}
@media (max-width: 760px) {
  .thead { display: none; }
  .row { grid-template-columns: 34px minmax(0, 1fr) auto; gap: 4px 10px; padding-top: 14px; padding-bottom: 14px; }
  .row .check { grid-column: 1; grid-row: 1; }
  .row .main { grid-column: 2; grid-row: 1; }
  .row .actions { grid-column: 3; grid-row: 1; margin-right: -8px; }
  .meta-group { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 16px; grid-column: 2 / -1; grid-row: 2; }
  .meta-group .prio { flex-direction: row; align-items: center; }
  .meta-group .meter-row { display: none; }
  .check { align-self: start; margin-top: 2px; }
  .page-head h1 { font-size: 22px; }
  .stat .num { font-size: 24px; }
  .btn-label { display: none; }
  .btn-primary { padding: 9px 12px; }
}
@media (max-width: 520px) {
  .stats { gap: 10px; }
  .stat { flex-direction: column; gap: 10px; padding: 14px; }
  form.m-form { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar" id="sidebar" aria-label="Sidebar">
    <div class="brand">
      <div class="logo"><svg class="i" viewBox="0 0 24 24" data-i="done" aria-hidden="true"></svg></div>
      <div><b>Study Planner</b><small>Priority dashboard</small></div>
    </div>
    <div class="nav-label">Views</div>
    <button class="nav-item active" data-view="all"><svg class="i" viewBox="0 0 24 24" data-i="list" aria-hidden="true"></svg>All tasks<span class="count" id="c-all">0</span></button>
    <button class="nav-item" data-view="overdue" id="nav-overdue"><svg class="i" viewBox="0 0 24 24" data-i="alert" aria-hidden="true"></svg>Overdue<span class="count" id="c-overdue">0</span></button>
    <button class="nav-item" data-view="week"><svg class="i" viewBox="0 0 24 24" data-i="calendar" aria-hidden="true"></svg>Due this week<span class="count" id="c-week">0</span></button>
    <button class="nav-item" data-view="done"><svg class="i" viewBox="0 0 24 24" data-i="done" aria-hidden="true"></svg>Completed<span class="count" id="c-done">0</span></button>
    <div class="nav-label">Subjects</div>
    <div id="subject-nav"></div>
    <div class="side-foot">
      <a class="nav-item" href="/export.csv" download="tasks.csv"><svg class="i" viewBox="0 0 24 24" data-i="download" aria-hidden="true"></svg>Export CSV</a>
      <div class="formula"><b>How priority works</b>(difficulty × hours) ÷ days left. Closer deadlines and bigger tasks rise to the top.</div>
    </div>
  </aside>
  <div class="scrim" id="scrim"></div>

  <main>
    <header class="topbar">
      <button class="icon-btn bordered" id="menu-btn" aria-label="Open menu"><svg class="i" viewBox="0 0 24 24" data-i="menu" aria-hidden="true"></svg></button>
      <div class="search">
        <svg class="i" viewBox="0 0 24 24" data-i="search" aria-hidden="true"></svg>
        <input id="search" type="search" placeholder="Search tasks or subjects" aria-label="Search tasks" autocomplete="off">
        <kbd>/</kbd>
      </div>
      <div class="spacer"></div>
      <button class="icon-btn bordered" id="theme" aria-label="Toggle dark mode" title="Toggle theme">
        <svg class="i i-moon" viewBox="0 0 24 24" data-i="moon" aria-hidden="true"></svg>
        <svg class="i i-sun" viewBox="0 0 24 24" data-i="sun" aria-hidden="true"></svg>
      </button>
      <button class="btn btn-primary" id="new-btn"><svg class="i" viewBox="0 0 24 24" data-i="plus" aria-hidden="true"></svg><span class="btn-label">New task</span></button>
    </header>

    <div class="page">
      <div class="page-head">
        <h1>Dashboard</h1>
        <p id="subtitle"></p>
      </div>

      <section class="stats" aria-label="Summary">
        <div class="card stat"><div class="ico"><svg class="i" viewBox="0 0 24 24" data-i="list" aria-hidden="true"></svg></div>
          <div><div class="lbl">Open tasks</div><div class="num" id="st-open">0</div><div class="sub" id="st-open-sub"></div></div></div>
        <div class="card stat" style="--c:#0ea5e9"><div class="ico"><svg class="i" viewBox="0 0 24 24" data-i="clock" aria-hidden="true"></svg></div>
          <div><div class="lbl">Hours remaining</div><div class="num" id="st-hours">0</div><div class="sub" id="st-hours-sub"></div></div></div>
        <div class="card stat" style="--c:var(--crit)"><div class="ico"><svg class="i" viewBox="0 0 24 24" data-i="alert" aria-hidden="true"></svg></div>
          <div><div class="lbl">Overdue</div><div class="num" id="st-late">0</div><div class="sub" id="st-late-sub"></div></div></div>
        <div class="card stat" style="--c:var(--high)"><div class="ico"><svg class="i" viewBox="0 0 24 24" data-i="calendar" aria-hidden="true"></svg></div>
          <div><div class="lbl">Due in 7 days</div><div class="num" id="st-week">0</div><div class="sub" id="st-week-sub"></div></div></div>
      </section>

      <section class="insights" aria-label="Insights">
        <div class="card next" id="next"></div>
        <div class="card"><div class="card-h"><h2>Workload by subject</h2><small>Open hours</small></div><div class="card-b" id="workload"></div></div>
        <div class="card"><div class="card-h"><h2>Hours due, next 14 days</h2><small id="tl-note"></small></div><div class="card-b"><div class="tl" id="timeline"></div></div></div>
      </section>

      <section class="card" aria-label="Task list">
        <div class="card-h">
          <div><h2 id="list-title">All tasks</h2><small id="list-sub"></small></div>
          <div class="list-tools">
            <label class="hint" for="sort" style="font-size:13px">Sort</label>
            <select class="sel" id="sort" aria-label="Sort tasks">
              <option value="priority">Priority</option><option value="deadline">Deadline</option><option value="hours">Hours</option>
              <option value="difficulty">Difficulty</option><option value="subject">Subject</option><option value="name">Name</option>
            </select>
            <button class="icon-btn bordered" id="dir" aria-label="Reverse sort order" title="Reverse order"><svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14M4.5 15.5L8 19l3.5-3.5M16 19V5M12.5 8.5L16 5l3.5 3.5"/></svg></button>
          </div>
        </div>
        <div class="thead" aria-hidden="true"><span></span><span>Task</span><span>Deadline</span><span>Effort</span><span>Priority</span><span></span></div>
        <div id="list" role="list"></div>
      </section>
    </div>
  </main>
</div>

<dialog id="modal" aria-labelledby="m-title">
  <div class="m-head"><h2 id="m-title">New task</h2><button class="icon-btn" type="button" id="m-close" aria-label="Close"><svg class="i" viewBox="0 0 24 24" data-i="x" aria-hidden="true"></svg></button></div>
  <form class="m-form" id="form" novalidate>
    <div class="fld"><label for="f-subject">Subject</label><input id="f-subject" name="subject" type="text" list="subjects" placeholder="e.g. Physics" autocomplete="off" required><datalist id="subjects"></datalist></div>
    <div class="fld"><label for="f-deadline">Deadline</label><input id="f-deadline" name="deadline" type="date" required></div>
    <div class="fld full"><label for="f-name">Task name</label><input id="f-name" name="name" type="text" placeholder="e.g. Lab report" autocomplete="off" required></div>
    <div class="fld"><label for="f-hours">Hours needed</label><input id="f-hours" name="hours" type="number" min="0.1" step="any" placeholder="e.g. 3" required></div>
    <fieldset class="fld"><legend>Difficulty</legend>
      <div class="seg" id="diff">
        <label><input type="radio" name="difficulty" value="1"><span>1</span></label>
        <label><input type="radio" name="difficulty" value="2"><span>2</span></label>
        <label><input type="radio" name="difficulty" value="3"><span>3</span></label>
        <label><input type="radio" name="difficulty" value="4"><span>4</span></label>
        <label><input type="radio" name="difficulty" value="5"><span>5</span></label>
      </div>
    </fieldset>
    <div class="preview" id="preview">Fill in the details to preview this task's priority.</div>
    <p class="form-error" id="form-error" role="alert"></p>
    <div class="m-foot"><button type="button" class="btn" id="m-cancel">Cancel</button><button type="submit" class="btn btn-primary" id="m-save">Add task</button></div>
  </form>
</dialog>

<div id="toasts" role="status" aria-live="polite"></div>
<noscript><p style="padding:24px">Please enable JavaScript to use Study Planner.</p></noscript>

<script>
(() => {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const ICONS = {
  plus: '<path d="M12 5v14M5 12h14"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  edit: '<path d="M4 20h4L18.5 9.5a2.1 2.1 0 0 0-3-3L5 17v3z"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>',
  moon: '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  alert: '<path d="M12 4l9 16H3L12 4z"/><path d="M12 10v4M12 17h.01"/>',
  calendar: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
  done: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.5l2.5 2.5 4.5-5"/>',
  download: '<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5M5 20h14"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  bolt: '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6L13 3z"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>'
};
const icon = name => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name]}</svg>`;
$$('[data-i]').forEach(el => { el.innerHTML = ICONS[el.dataset.i] || ''; });

/* ---------- state ---------- */
const state = { tasks: [], view: 'all', subject: null, q: '', sort: 'priority', rev: false, editing: null };
const VIEW_TITLES = { all: 'All tasks', overdue: 'Overdue', week: 'Due this week', done: 'Completed' };
const LEVELS = [
  { min: 8, key: 'crit', label: 'Critical' }, { min: 4, key: 'high', label: 'High' },
  { min: 1.5, key: 'med', label: 'Medium' }, { min: 0, key: 'low', label: 'Low' }
];
const level = s => LEVELS.find(l => s >= l.min);
const SORTS = {
  priority: (a, b) => b.score - a.score || a.deadline.localeCompare(b.deadline),
  deadline: (a, b) => a.deadline.localeCompare(b.deadline),
  hours: (a, b) => b.hours - a.hours,
  difficulty: (a, b) => b.difficulty - a.difficulty,
  subject: (a, b) => a.subject.localeCompare(b.subject),
  name: (a, b) => a.name.localeCompare(b.name)
};

/* ---------- helpers ---------- */
const subjKey = s => s.trim().toLowerCase();
const hue = s => { let h = 0; for (const c of subjKey(s)) h = (h * 31 + c.charCodeAt(0)) % 360; return h; };
const fmtH = h => (Math.round(h * 10) / 10) + 'h';
const plural = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
function parseISO(iso) { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d); }
const fmtDate = iso => parseISO(iso).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' });
function rel(d) {
  if (d < 0) return `${plural(-d, 'day')} overdue`;
  if (d === 0) return 'Due today';
  if (d === 1) return 'Due tomorrow';
  return `In ${d} days`;
}
const relClass = d => (d < 0 ? 'late' : d <= 2 ? 'soon' : '');
const chip = s => `<span class="chip" style="--h:${hue(s)}">${esc(s)}</span>`;
const dots = n => `<span class="dots" aria-label="Difficulty ${n} of 5">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= n ? 'on' : ''}"></i>`).join('')}</span>`;

async function api(method, url, body) {
  const res = await fetch(url, {
    method, headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined
  });
  let data = null;
  try { data = await res.json(); } catch (e) { /* no body */ }
  if (!res.ok) throw new Error((data && data.error) || 'Something went wrong. Please try again.');
  return data;
}
const apply = data => { state.tasks = data; render(); };

function toast(msg, action) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.innerHTML = `<span>${esc(msg)}</span>`;
  const remove = () => el.remove();
  if (action) {
    const b = document.createElement('button');
    b.textContent = action.label;
    b.addEventListener('click', async () => { remove(); try { await action.fn(); } catch (e) { toast(e.message); } });
    el.appendChild(b);
  }
  $('#toasts').appendChild(el);
  setTimeout(remove, action ? 6500 : 3200);
}

/* ---------- derived data ---------- */
const open = () => state.tasks.filter(t => !t.done);
function visible() {
  let list = state.tasks.filter(t => {
    if (state.view === 'done') return t.done;
    if (t.done) return false;
    if (state.view === 'overdue') return t.days_left < 0;
    if (state.view === 'week') return t.days_left >= 0 && t.days_left <= 7;
    return true;
  });
  if (state.subject) list = list.filter(t => subjKey(t.subject) === state.subject);
  const q = state.q.trim().toLowerCase();
  if (q) list = list.filter(t => (t.name + ' ' + t.subject).toLowerCase().includes(q));
  list.sort(SORTS[state.sort]);
  if (state.rev) list.reverse();
  return list;
}

/* ---------- render ---------- */
function renderSidebar() {
  const o = open();
  $('#c-all').textContent = o.length;
  $('#c-overdue').textContent = o.filter(t => t.days_left < 0).length;
  $('#c-week').textContent = o.filter(t => t.days_left >= 0 && t.days_left <= 7).length;
  $('#c-done').textContent = state.tasks.length - o.length;
  $('#nav-overdue').classList.toggle('alert', o.some(t => t.days_left < 0));
  const subs = new Map();
  state.tasks.forEach(t => {
    const k = subjKey(t.subject);
    const e = subs.get(k) || { name: t.subject, n: 0 };
    if (!t.done) e.n++;
    subs.set(k, e);
  });
  $('#subject-nav').innerHTML = [...subs.entries()].sort((a, b) => a[1].name.localeCompare(b[1].name)).map(([k, e]) =>
    `<button class="nav-item ${state.subject === k ? 'active' : ''}" data-subject="${esc(k)}"><span class="dot" style="--h:${hue(e.name)}"></span>${esc(e.name)}<span class="count">${e.n}</span></button>`
  ).join('') || '<div class="hint" style="padding:4px 10px">Subjects appear here.</div>';
  $$('.nav-item[data-view]').forEach(b => b.classList.toggle('active', b.dataset.view === state.view && !state.subject));
  $('#subjects').innerHTML = [...subs.values()].map(e => `<option value="${esc(e.name)}">`).join('');
}

function renderStats() {
  const o = open();
  const done = state.tasks.length - o.length;
  const late = o.filter(t => t.days_left < 0);
  const week = o.filter(t => t.days_left >= 0 && t.days_left <= 7);
  const sum = a => a.reduce((x, t) => x + t.hours, 0);
  $('#st-open').textContent = o.length;
  $('#st-open-sub').textContent = state.tasks.length ? `${done} of ${state.tasks.length} completed` : 'Nothing added yet';
  $('#st-hours').textContent = fmtH(sum(o));
  $('#st-hours-sub').textContent = o.length ? `${fmtH(sum(o) / o.length)} per task on average` : 'All clear';
  $('#st-late').textContent = late.length;
  $('#st-late-sub').textContent = late.length ? `${fmtH(sum(late))} of work behind` : 'Nothing overdue';
  $('#st-week').textContent = week.length;
  $('#st-week-sub').textContent = week.length ? `${fmtH(sum(week))} of work coming up` : 'A quiet week';
  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });
  $('#subtitle').textContent = `${today} · ${o.length ? plural(o.length, 'open task') : 'no open tasks'}`;
}

function renderNext() {
  const top = [...open()].sort(SORTS.priority)[0];
  const el = $('#next');
  if (!top) {
    el.innerHTML = `<div class="card-b"><div class="eyebrow">Up next</div><h3>${state.tasks.length ? "You're all caught up" : 'Add your first task'}</h3>
      <div class="facts"><span>${state.tasks.length ? 'Nothing left to do. Enjoy the break.' : 'Tasks are ranked automatically by urgency.'}</span></div>
      <div class="acts"><button class="btn" data-act="new">${icon('plus')}New task</button></div></div>`;
    return;
  }
  const lv = level(top.score);
  el.innerHTML = `<div class="card-b">
    <div class="top-row"><span class="eyebrow">Up next · highest priority</span><span class="badge-light">${lv.label}</span></div>
    <h3>${esc(top.name)}</h3>
    <div class="facts"><span>${icon('bolt')}${esc(top.subject)}</span><span>${icon('calendar')}${esc(rel(top.days_left))}</span><span>${icon('clock')}${fmtH(top.hours)} · difficulty ${top.difficulty}/5</span></div>
    <div class="acts"><button class="btn" data-act="done" data-id="${top.id}">${icon('check')}Mark done</button><button class="btn alt" data-act="edit" data-id="${top.id}">${icon('edit')}Edit</button></div></div>`;
}

function renderWorkload() {
  const m = new Map();
  open().forEach(t => { const k = subjKey(t.subject); const e = m.get(k) || { name: t.subject, h: 0 }; e.h += t.hours; m.set(k, e); });
  const rows = [...m.values()].sort((a, b) => b.h - a.h).slice(0, 7);
  const max = rows.length ? rows[0].h : 1;
  $('#workload').innerHTML = rows.length ? rows.map(r =>
    `<div class="wl-row" style="--h:${hue(r.name)}"><div class="nm"><span class="dot"></span><span title="${esc(r.name)}">${esc(r.name)}</span></div>
     <div class="track"><i style="width:${Math.max(4, r.h / max * 100)}%"></i></div><span class="hrs">${fmtH(r.h)}</span></div>`
  ).join('') : '<div class="hint" style="padding:18px 0">No open work. Add a task to see your workload.</div>';
}

function renderTimeline() {
  const o = open();
  const cols = [{ late: true, h: 0, n: 0, lab: 'Late', sub: '' }];
  const now = new Date();
  for (let i = 0; i < 14; i++) {
    const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + i);
    cols.push({ i, h: 0, n: 0, lab: String(d.getDate()), sub: d.toLocaleDateString(undefined, { weekday: 'narrow' }),
      title: d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' }) });
  }
  o.forEach(t => {
    const c = t.days_left < 0 ? cols[0] : t.days_left < 14 ? cols[t.days_left + 1] : null;
    if (c) { c.h += t.hours; c.n++; }
  });
  const max = Math.max(1, ...cols.map(c => c.h));
  $('#tl-note').textContent = cols.some(c => c.h) ? `Peak ${fmtH(max)}` : '';
  $('#timeline').innerHTML = cols.map(c => {
    const cls = ['col', c.late ? 'late' : '', c.i === 0 ? 'today' : '', c.h ? '' : 'none'].join(' ');
    const pct = c.h ? Math.max(6, c.h / max * 100) : 0;
    const title = c.late ? `Overdue: ${fmtH(c.h)} across ${plural(c.n, 'task')}` : `${c.title}: ${fmtH(c.h)} across ${plural(c.n, 'task')}`;
    return `<div class="${cls}" title="${esc(title)}"><div class="barw">${c.h ? `<span class="val" style="bottom:calc(${pct}% + 3px)">${Math.round(c.h * 10) / 10}</span>` : ''}<i style="height:${pct}%"></i></div>
      <div class="lab"><b>${esc(c.lab)}</b>${esc(c.sub)}</div></div>`;
  }).join('');
}

function rowHTML(t) {
  const lv = level(t.score);
  const prio = t.done
    ? '<span class="badge done-b">Completed</span>'
    : `<span class="badge ${lv.key}">${lv.label}</span><div class="meter-row"><div class="meter" title="Score ${t.score.toFixed(2)}"><i class="${lv.key}" style="width:${Math.min(100, t.score / 10 * 100)}%"></i></div><small>${t.score.toFixed(1)}</small></div>`;
  return `<div class="row ${t.done ? 'done' : ''}" role="listitem" data-id="${t.id}">
    <button class="check" data-act="done" data-id="${t.id}" aria-label="${t.done ? 'Mark as not done' : 'Mark as done'}" title="${t.done ? 'Mark as not done' : 'Mark as done'}">${icon('check')}</button>
    <div class="cell main"><div class="t-name" title="${esc(t.name)}">${esc(t.name)}</div>${chip(t.subject)}</div>
    <div class="meta-group">
      <div class="cell due"><div class="d1">${esc(fmtDate(t.deadline))}</div><small class="${t.done ? '' : relClass(t.days_left)}">${t.done ? 'Completed' : esc(rel(t.days_left))}</small></div>
      <div class="cell effort"><div class="d1">${fmtH(t.hours)}</div><small>${dots(t.difficulty)}</small></div>
      <div class="cell prio">${prio}</div>
    </div>
    <div class="cell actions"><button class="icon-btn" data-act="edit" data-id="${t.id}" aria-label="Edit task" title="Edit">${icon('edit')}</button><button class="icon-btn danger" data-act="delete" data-id="${t.id}" aria-label="Delete task" title="Delete">${icon('trash')}</button></div>
  </div>`;
}

function renderList() {
  const list = visible();
  const title = state.subject ? `${(state.tasks.find(t => subjKey(t.subject) === state.subject) || { subject: state.subject }).subject}` : VIEW_TITLES[state.view];
  $('#list-title').textContent = title;
  $('#list-sub').textContent = plural(list.length, 'task') + (state.q ? ` matching “${state.q}”` : '');
  if (list.length) { $('#list').innerHTML = list.map(rowHTML).join(''); return; }
  const filtered = state.q || state.subject || state.view !== 'all';
  const none = !state.tasks.length;
  $('#list').innerHTML = `<div class="empty"><div class="art">${icon(none ? 'plus' : 'search')}</div>
    <h3>${none ? 'No tasks yet' : filtered ? 'Nothing to show here' : "You're all caught up"}</h3>
    <div>${none ? 'Add your first task and it will be ranked automatically.' : filtered ? 'Try a different view, subject or search.' : 'Every task is done.'}</div>
    ${none ? `<button class="btn btn-primary" data-act="new">${icon('plus')}New task</button>` : ''}</div>`;
}

function render() { renderSidebar(); renderStats(); renderNext(); renderWorkload(); renderTimeline(); renderList(); }

/* ---------- modal ---------- */
const modal = $('#modal'), form = $('#form');
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

function openModal(task) {
  state.editing = task ? task.id : null;
  $('#m-title').textContent = task ? 'Edit task' : 'New task';
  $('#m-save').textContent = task ? 'Save changes' : 'Add task';
  form.reset();
  $('#form-error').textContent = '';
  if (task) {
    form.subject.value = task.subject; form.name.value = task.name; form.deadline.value = task.deadline; form.hours.value = task.hours;
    const r = form.querySelector(`input[name=difficulty][value="${task.difficulty}"]`); if (r) r.checked = true;
  } else {
    const d = new Date(); d.setDate(d.getDate() + 7); form.deadline.value = iso(d);
    if (state.subject) form.subject.value = (state.tasks.find(t => subjKey(t.subject) === state.subject) || {}).subject || '';
  }
  updatePreview();
  if (!modal.open) modal.showModal();
  (task ? form.name : form.subject.value ? form.name : form.subject).focus();
}
function readForm() {
  const f = new FormData(form);
  return { subject: String(f.get('subject') || '').trim(), name: String(f.get('name') || '').trim(), deadline: String(f.get('deadline') || ''),
    hours: String(f.get('hours') || ''), difficulty: String(f.get('difficulty') || '') };
}
function check(v) {
  if (!v.subject) return 'Please enter a subject.';
  if (!v.name) return 'Please enter a task name.';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v.deadline)) return 'Please choose a deadline.';
  if (!(Number(v.hours) > 0)) return 'Hours must be a number above 0.';
  if (!['1', '2', '3', '4', '5'].includes(v.difficulty)) return 'Please pick a difficulty from 1 to 5.';
  return '';
}
function updatePreview() {
  const v = readForm(), el = $('#preview');
  if (/^\d{4}-\d{2}-\d{2}$/.test(v.deadline) && Number(v.hours) > 0 && v.difficulty) {
    const dl = Math.round((parseISO(v.deadline) - parseISO(iso(new Date()))) / 86400000);
    const score = Number(v.difficulty) * Number(v.hours) / Math.max(dl, 1);
    const lv = level(score);
    el.innerHTML = `<span class="badge ${lv.key}">${lv.label}</span><span>Score ${score.toFixed(2)} · ${esc(rel(dl).toLowerCase())}</span>`;
  } else el.textContent = "Fill in the details to preview this task's priority.";
}
form.addEventListener('input', updatePreview);
form.addEventListener('change', updatePreview);
form.addEventListener('submit', async e => {
  e.preventDefault();
  const v = readForm(), err = check(v);
  $('#form-error').textContent = err;
  if (err) return;
  const body = { ...v, hours: Number(v.hours), difficulty: Number(v.difficulty) };
  const btn = $('#m-save'); btn.disabled = true;
  try {
    if (state.editing !== null) { apply(await api('PATCH', '/api/tasks/' + state.editing, body)); toast('Task updated'); }
    else { apply(await api('POST', '/api/tasks', body)); toast('Task added'); }
    modal.close();
  } catch (ex) { $('#form-error').textContent = ex.message; }
  finally { btn.disabled = false; }
});
$('#m-close').addEventListener('click', () => modal.close());
$('#m-cancel').addEventListener('click', () => modal.close());
modal.addEventListener('click', e => { if (e.target === modal) modal.close(); });

/* ---------- actions ---------- */
async function toggleDone(id) {
  const t = state.tasks.find(x => x.id === id); if (!t) return;
  try { apply(await api('PATCH', '/api/tasks/' + id, { done: !t.done })); toast(t.done ? 'Marked as not done' : 'Nice work. Marked as done.'); }
  catch (e) { toast(e.message); }
}
async function removeTask(id) {
  const t = state.tasks.find(x => x.id === id); if (!t) return;
  try {
    apply(await api('DELETE', '/api/tasks/' + id));
    toast(`Deleted “${t.name}”`, { label: 'Undo', fn: async () => {
      apply(await api('POST', '/api/tasks', { subject: t.subject, name: t.name, deadline: t.deadline, hours: t.hours, difficulty: t.difficulty, done: t.done }));
    } });
  } catch (e) { toast(e.message); }
}
document.addEventListener('click', e => {
  const a = e.target.closest('[data-act]');
  if (a) {
    const id = Number(a.dataset.id), act = a.dataset.act;
    if (act === 'new') openModal();
    else if (act === 'edit') openModal(state.tasks.find(t => t.id === id));
    else if (act === 'done') toggleDone(id);
    else if (act === 'delete') removeTask(id);
    return;
  }
  const v = e.target.closest('.nav-item[data-view]');
  if (v) { state.view = v.dataset.view; state.subject = null; document.body.classList.remove('menu-open'); render(); return; }
  const s = e.target.closest('.nav-item[data-subject]');
  if (s) { state.subject = state.subject === s.dataset.subject ? null : s.dataset.subject; if (state.subject) state.view = 'all'; document.body.classList.remove('menu-open'); render(); }
});
$('#new-btn').addEventListener('click', () => openModal());
$('#search').addEventListener('input', e => { state.q = e.target.value; renderList(); });
$('#sort').addEventListener('change', e => { state.sort = e.target.value; state.rev = false; renderList(); });
$('#dir').addEventListener('click', () => { state.rev = !state.rev; renderList(); });
$('#menu-btn').addEventListener('click', () => document.body.classList.add('menu-open'));
$('#scrim').addEventListener('click', () => document.body.classList.remove('menu-open'));
$('#theme').addEventListener('click', () => {
  const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', t);
  try { localStorage.setItem('sp-theme', t); } catch (e) { /* storage blocked */ }
});
document.addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey || e.altKey || modal.open) return;
  const tag = (document.activeElement && document.activeElement.tagName) || '';
  if (/INPUT|TEXTAREA|SELECT/.test(tag)) { if (e.key === 'Escape') document.activeElement.blur(); return; }
  if (e.key === 'n') { e.preventDefault(); openModal(); }
  else if (e.key === '/') { e.preventDefault(); $('#search').focus(); }
});

/* ---------- boot ---------- */
render();
api('GET', '/api/tasks').then(apply).catch(e => toast(e.message));
})();
</script>
</body>
</html>
'''


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json", headers=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _task_index(self):
        parts = self.path.split("?")[0].strip("/").split("/")
        if len(parts) == 3 and parts[:2] == ["api", "tasks"] and parts[2].isdigit():
            return int(parts[2])
        return None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/tasks":
            self._send(200, ranked_tasks())
        elif path == "/export.csv":
            if os.path.exists(FILE):
                with open(FILE, "rb") as f:
                    data = f.read()
            else:
                data = (",".join(FIELDS) + "\n").encode()
            self._send(200, data, "text/csv; charset=utf-8",
                       {"Content-Disposition": 'attachment; filename="tasks.csv"'})
        else:
            self._send(404, {"error": "Not found."})

    def do_POST(self):
        if self.path.split("?")[0] != "/api/tasks":
            return self._send(404, {"error": "Not found."})
        task, error = validate(self._json())
        if error:
            return self._send(400, {"error": error})
        tasks = load_tasks()
        tasks.append(task)
        save_tasks(tasks)
        self._send(201, ranked_tasks())

    def do_PATCH(self):
        index = self._task_index()
        tasks = load_tasks()
        if index is None or index >= len(tasks):
            return self._send(404, {"error": "Task not found."})
        changes = {k: v for k, v in self._json().items() if k in FIELDS}
        task, error = validate({**tasks[index], **changes})
        if error:
            return self._send(400, {"error": error})
        tasks[index] = task
        save_tasks(tasks)
        self._send(200, ranked_tasks())

    def do_DELETE(self):
        index = self._task_index()
        tasks = load_tasks()
        if index is None or index >= len(tasks):
            return self._send(404, {"error": "Task not found."})
        tasks.pop(index)
        save_tasks(tasks)
        self._send(200, ranked_tasks())

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    server = None
    for port in range(8000, 8011):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if server is None:
        sys.exit("Could not find a free port between 8000 and 8010.")
    url = f"http://localhost:{port}"
    print(f"Study Planner running at {url}")
    print("Press Ctrl+C to stop.")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
