"""Перетворює зібрані звіти reports/LR*.md у PDF (через Chrome).
Запуск:  python reports/build.py  &&  python reports/to_pdf.py
Файли: reports/pdf/Лук'янчук_ІТШІз-23-1_ЛР_N.pdf
"""
import html, re, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
NAME = "Лук'янчук_ІТШІз-23-1"

CSS = """
@page { size: A4; margin: 20mm 15mm 20mm 25mm; }
body { font-family: 'Times New Roman', serif; font-size: 14pt; line-height: 1.4; color: #000; }
h1 { text-align: center; font-size: 18pt; margin: 0 0 12pt; }
h2 { font-size: 15pt; margin: 18pt 0 8pt; page-break-after: avoid; }
h3 { font-size: 14pt; margin: 14pt 0 6pt; page-break-after: avoid; }
p, li { text-align: justify; margin: 4pt 0; }
code { font-family: Consolas, monospace; font-size: 11pt; background: #f2f2f2; padding: 0 2px; }
pre { font-family: Consolas, monospace; font-size: 9pt; line-height: 1.25; background: #f6f6f6;
      border: 1px solid #ddd; padding: 6pt 8pt; white-space: pre-wrap; word-break: break-all; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 12pt; }
td, th { border: 1px solid #555; padding: 3pt 6pt; vertical-align: top; text-align: left; }
th { background: #eee; }
figure { text-align: center; margin: 10pt 0; page-break-inside: avoid; }
figure img { max-width: 100%; border: 1px solid #ccc; }
figcaption { font-style: italic; font-size: 12pt; margin-top: 4pt; }
.missing { color: #c00; border: 2px dashed #c00; padding: 14pt; }
"""


def inline(t):
    t = html.escape(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)
    return t


def md_to_html(md_path):
    lines = md_path.read_text(encoding="utf-8").splitlines()
    out, i, lst = [], 0, None
    def close_list():
        nonlocal lst
        if lst: out.append(f"</{lst}>"); lst = None
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            close_list(); i += 1; code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i]); i += 1
            out.append("<pre>" + html.escape("\n".join(code)) + "</pre>")
        elif line.startswith("|"):
            close_list(); rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if not all(re.fullmatch(r"-+", c) for c in cells): rows.append(cells)
                i += 1
            out.append("<table>" + "".join(
                "<tr>" + "".join(f"<{'th' if r == 0 else 'td'}>{inline(c)}</{'th' if r == 0 else 'td'}>" for c in row) + "</tr>"
                for r, row in enumerate(rows)) + "</table>")
            continue
        elif m := re.match(r"!\[(.*)\]\((.+)\)", line):
            close_list()
            img = md_path.parent / m.group(2)
            if img.exists():
                out.append(f'<figure><img src="{img.as_uri()}"><figcaption>{inline(m.group(1))}</figcaption></figure>')
            else:
                out.append(f'<figure class="missing">Тут має бути скріншот: {inline(m.group(1))}<br>'
                           f'(збережіть файл як <code>reports/{m.group(2)}</code>)</figure>')
        elif m := re.match(r"(#+) (.*)", line):
            close_list(); n = len(m.group(1)); out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
        elif m := re.match(r"\s*(-|\d+\.) (.*)", line):
            tag = "ul" if m.group(1) == "-" else "ol"
            if lst != tag: close_list(); out.append(f"<{tag}>"); lst = tag
            out.append(f"<li>{inline(m.group(2))}</li>")
        elif line.startswith(">"):
            close_list(); out.append(f'<p class="missing">{inline(line.lstrip("> "))}</p>')
        elif line.strip() in ("", "---"):
            close_list()
        else:
            close_list(); out.append(f"<p>{inline(line)}</p>")
        i += 1
    close_list()
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{''.join(out)}</body></html>"


def main():
    pdf_dir = HERE / "pdf"; pdf_dir.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        for md in sorted(HERE.glob("LR*.md")):
            n = md.stem[-1]
            tmp = HERE / f"_{md.stem}.html"
            tmp.write_text(md_to_html(md), encoding="utf-8")
            pg = b.new_page()
            pg.goto(tmp.as_uri()); pg.wait_for_load_state("networkidle")
            out = pdf_dir / f"{NAME}_ЛР_{n}.pdf"
            pg.pdf(path=str(out), format="A4", print_background=True, display_header_footer=True,
                   header_template="<span></span>",
                   footer_template="<div style='font-size:9pt;width:100%;text-align:center'><span class='pageNumber'></span></div>",
                   margin={"top": "20mm", "bottom": "20mm", "left": "25mm", "right": "15mm"})
            pg.close(); tmp.unlink()
            print("pdf:", out.name)
        b.close()


if __name__ == "__main__":
    main()
