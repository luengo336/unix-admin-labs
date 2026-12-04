"""Запис відео лабораторних.

Команди виконуються по-справжньому (вивід знімається одразу), а потім відтворюються
в записі вікна терміналу з реальним виводом. Сторінки (сайт, pgAdmin, GitHub)
записуються наживо в Chrome. Кожен сегмент має текст озвучки; сегмент триває не менше,
ніж потрібно, щоб цей текст прочитати. На виході: mp4 + srt (субтитри-підказки) + md з таймінгом.
"""
import html, json, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shots"))
from shot import ansi_to_html  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

W, H = 1280, 720
CHARS_PER_SEC = 12.5          # темп читання тексту озвучки
STUDENT = "Лук'янчук Олексій Валерійович"
GROUP = "ІТШІз-23-1"


def read_time(text):
    return len(text) / CHARS_PER_SEC + 1.2


TERM_PAGE = """<html><head><meta charset="utf-8"><style>
html,body{margin:0;height:100%;background:#2b2b2b;font-family:Consolas,'DejaVu Sans Mono',monospace}
#win{position:absolute;inset:16px;border-radius:8px;overflow:hidden;background:#1e1e1e;box-shadow:0 4px 20px #000a;display:flex;flex-direction:column}
#bar{background:#3c3c3c;color:#ddd;font:14px system-ui;padding:8px 12px;display:flex}
#bar span.t{flex:1;text-align:center}
#out{flex:1;overflow:hidden;padding:12px 16px;color:#d4d4d4;font-size:17px;line-height:1.35;white-space:pre-wrap;word-break:break-all}
.p{color:#69db7c}.c{color:#fff}.cur{background:#ddd;color:#1e1e1e}
</style></head><body><div id="win"><div id="bar"><span style="color:#ff5f56">●</span>&nbsp;<span style="color:#ffbd2e">●</span>&nbsp;<span style="color:#27c93f">●</span><span class="t">__TITLE__</span></div><div id="out"></div></div>
<script>
const STEPS = __STEPS__, PROMPT = __PROMPT__;
const out = document.getElementById('out');
const sleep = ms => new Promise(r => setTimeout(r, ms));
function add(h){ const d=document.createElement('div'); d.innerHTML=h; out.appendChild(d); out.scrollTop=out.scrollHeight; return d; }
(async () => {
  await sleep(700);
  for (const s of STEPS) {
    const line = add('<span class="p"></span> <span class="c"></span><span class="cur"> </span>');
    line.children[0].textContent = PROMPT;
    await sleep(400);
    for (const ch of s.cmd) { line.children[1].textContent += ch; await sleep(38); }
    await sleep(350); line.children[2].remove();
    const n = s.out.length, per = n ? Math.max(6, Math.min(70, s.ms / n)) : 0;
    for (const l of s.out) { add(l || '&nbsp;'); await sleep(per); }
    await sleep(800);
  }
  add('<span class="p"></span> <span class="cur"> </span>').children[0].textContent = PROMPT;
  window.done = true;
})();
</script></body></html>"""

CARD_PAGE = """<html><head><meta charset="utf-8"><style>
body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#1f2a44,#3b5bdb);font-family:system-ui;color:#fff;text-align:center}
h1{font-size:46px;margin:0 0 10px} h2{font-size:26px;font-weight:400;margin:0 0 40px;opacity:.9;max-width:1000px}
p{font-size:22px;margin:6px;opacity:.85}
</style></head><body><div><h1>__H1__</h1><h2>__H2__</h2>__LINES__</div></body></html>"""


class Recorder:
    def __init__(self, name, out_dir):
        self.name, self.out_dir = name, Path(out_dir)
        import tempfile
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.tmp = Path(tempfile.mkdtemp(prefix="labvideo_"))   # поза OneDrive
        self.segments = []   # (mp4_path, say)
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(channel="chrome")

    # --- запис одного сегмента ---
    def _record(self, say, action):
        ctx = self.browser.new_context(viewport={"width": W, "height": H},
                                       record_video_dir=str(self.tmp), record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        t0 = time.time()
        action(page)
        rest = read_time(say) - (time.time() - t0)
        if rest > 0:
            page.wait_for_timeout(int(rest * 1000))
        page.wait_for_timeout(500)
        video = page.video
        ctx.close()
        webm = Path(video.path())
        mp4 = self.tmp / f"{len(self.segments):02d}.mp4"
        # обрізаємо білий кадр на початку (0.3 c), приводимо до 30 fps h264
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.3", "-i", str(webm),
                        "-vf", f"fps=30,scale={W}:{H},setsar=1", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "23", "-pix_fmt", "yuv420p", str(mp4)], check=True)
        webm.unlink()
        self.segments.append((mp4, say))
        print(f"  сегмент {len(self.segments)}: {self.duration(mp4):.1f} c", flush=True)

    def card(self, h1, h2, lines, say):
        page_html = (CARD_PAGE.replace("__H1__", html.escape(h1)).replace("__H2__", html.escape(h2))
                     .replace("__LINES__", "".join(f"<p>{html.escape(l)}</p>" for l in lines)))
        self._record(say, lambda p: p.set_content(page_html))

    def term(self, title, prompt, steps, say, max_lines=60, ms_per_output=2500):
        """steps: [(команда, реальний_вивід)]"""
        data = []
        for cmd, output in steps:
            lines = output.split("\n") if output else []
            if len(lines) > max_lines:
                lines = ["..."] + lines[-max_lines:]
            data.append({"cmd": cmd, "out": [ansi_to_html(l) for l in lines],
                         "ms": min(ms_per_output * max(1, len(lines) / 25), 6000)})
        page_html = (TERM_PAGE.replace("__TITLE__", html.escape(title))
                     .replace("__STEPS__", json.dumps(data, ensure_ascii=False))
                     .replace("__PROMPT__", json.dumps(prompt, ensure_ascii=False)))

        def act(p):
            p.set_content(page_html)
            p.wait_for_function("window.done === true", timeout=600000)
        self._record(say, act)

    def web(self, say, action):
        """action(page) — навігація та дії на сторінці (записуються наживо)."""
        self._record(say, action)

    # --- збирання ---
    @staticmethod
    def duration(path):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True)
        return float(r.stdout.strip())

    def finish(self, title):
        self.browser.close(); self.pw.stop()
        lst = self.tmp / "list.txt"
        lst.write_text("".join(f"file '{p.name}'\n" for p, _ in self.segments), encoding="utf-8")
        mp4 = self.out_dir / f"{self.name}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt",
                        "-c", "copy", str(mp4.resolve())], check=True, cwd=self.tmp)
        # субтитри-підказки та текст озвучки з таймінгом
        srt, md, t = [], [f"# {title}\n", f"Відео: `{mp4.name}`. Читайте кожен фрагмент, коли на годиннику відео з'являється вказаний час.\n"], 0.0
        fmt = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(s % 1 * 1000):03d}"
        mmss = lambda s: f"{int(s // 60)}:{int(s % 60):02d}"
        for i, (p, say) in enumerate(self.segments, 1):
            d = self.duration(p)
            srt.append(f"{i}\n{fmt(t + 0.2)} --> {fmt(t + d - 0.2)}\n{say}\n")
            md.append(f"**[{mmss(t)} – {mmss(t + d)}]** {say}\n")
            t += d
        (self.out_dir / f"{self.name}.srt").write_text("\n".join(srt), encoding="utf-8")
        (self.out_dir / f"{self.name}_озвучка.md").write_text("\n".join(md), encoding="utf-8")
        shutil.rmtree(self.tmp, ignore_errors=True)
        print(f"ГОТОВО: {mp4.name}, тривалість {mmss(t)}")
