"""Допоміжний модуль для скріншотів звітів.

term(...) — виконує команди по-справжньому і знімає їх реальний вивід у вікні в стилі терміналу.
web(...)  — знімок сторінки у браузері Chrome (Playwright).
"""
import html
import re
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "screenshots"
BASH = r"C:\Program Files\Git\bin\bash.exe"

ANSI_COLORS = {"31": "#ff6b6b", "32": "#69db7c", "33": "#ffd43b", "34": "#74c0fc",
               "35": "#e599f7", "36": "#66d9e8", "1": None}


def sh(cmd, runner=None, cwd=None, timeout=900):
    """Виконати команду в bash (або через runner, напр. docker exec) і повернути вивід."""
    args = (runner or [BASH, "-lc"]) + [cmd]
    env = None
    if runner is None:
        import os
        env = dict(os.environ, MSYS_NO_PATHCONV="1", TERM="dumb")
    p = subprocess.run(args, cwd=cwd, capture_output=True, timeout=timeout, env=env)
    out = (p.stdout + p.stderr).decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    return out.rstrip("\n")


def ansi_to_html(text):
    text = html.escape(text)
    parts, open_span = [], False
    for chunk in re.split(r"(\x1b\[[0-9;]*m)", text):
        m = re.fullmatch(r"\x1b\[([0-9;]*)m", chunk)
        if not m:
            parts.append(chunk)
            continue
        codes = [c for c in m.group(1).split(";") if c]
        if open_span:
            parts.append("</span>"); open_span = False
        color = next((ANSI_COLORS[c] for c in codes if ANSI_COLORS.get(c)), None)
        if color:
            parts.append(f'<span style="color:{color}">'); open_span = True
    if open_span:
        parts.append("</span>")
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", "".join(parts))


def _shoot_html(page_html, out_path, width):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": width, "height": 300}, device_scale_factor=1.5)
        pg.set_content(page_html)
        pg.locator("#win").screenshot(path=str(out_path))
        b.close()
    print("shot:", out_path.relative_to(ROOT))


def term(out, title, steps, prompt="student@ubuntu:~$", max_lines=45, width=1000):
    """steps: список (команда_для_показу, вивід). Довгий вивід обрізається зверху (як прокрутка)."""
    body = []
    for cmd, output in steps:
        body.append(f'<span style="color:#69db7c">{html.escape(prompt)}</span> '
                    f'<span style="color:#fff">{html.escape(cmd)}</span>')
        lines = output.split("\n") if output else []
        if len(lines) > max_lines:
            lines = ["..."] + lines[-max_lines:]
        if lines:
            body.append(ansi_to_html("\n".join(lines)))
    page = f"""<html><body style="margin:0;background:#fff">
<div id="win" style="display:inline-block;width:{width-40}px;margin:20px;border-radius:8px;overflow:hidden;
 box-shadow:0 4px 18px rgba(0,0,0,.35);font-family:Consolas,'DejaVu Sans Mono',monospace">
 <div style="background:#3c3c3c;color:#ddd;padding:7px 12px;font:13px system-ui;display:flex;align-items:center">
  <span style="color:#ff5f56">●</span>&nbsp;<span style="color:#ffbd2e">●</span>&nbsp;<span style="color:#27c93f">●</span>
  <span style="flex:1;text-align:center">{html.escape(title)}</span></div>
 <pre style="margin:0;padding:12px 14px;background:#1e1e1e;color:#d4d4d4;font-size:13px;line-height:1.35;
  white-space:pre-wrap;word-break:break-all">{"<br>".join(body)}</pre></div></body></html>"""
    _shoot_html(page, OUT / out, width)


def web(out, url, width=1200, height=750, full_page=False, before=None):
    """Знімок сторінки. before(page) — дії перед знімком (кліки тощо)."""
    path = OUT / out
    path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": width, "height": height})
        pg.goto(url, wait_until="networkidle", timeout=60000)
        if before:
            before(pg)
        pg.screenshot(path=str(path), full_page=full_page)
        b.close()
    print("shot:", path.relative_to(ROOT))
