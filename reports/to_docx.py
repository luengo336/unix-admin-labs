"""Перетворює зібрані звіти reports/LR*.md у Word (.docx). Запуск: python reports/to_docx.py"""
import re, pathlib
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

def add_inline(p, text):
    for part in re.split(r"(\*\*.+?\*\*|`[^`]+`)", text):
        if not part: continue
        if part.startswith("**"): p.add_run(part[2:-2]).bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1]); r.font.name = "Consolas"; r.font.size = Pt(10)
        else: p.add_run(part)

def convert(md_path):
    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(14)
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            i += 1; code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i]); i += 1
            p = doc.add_paragraph(); r = p.add_run("\n".join(code))
            r.font.name = "Consolas"; r.font.size = Pt(9)
            p.paragraph_format.space_after = Pt(6)
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if not all(re.fullmatch(r"-+", c) for c in cells): rows.append(cells)
                i += 1
            t = doc.add_table(rows=len(rows), cols=len(rows[0])); t.style = "Table Grid"
            for ri, row in enumerate(rows):
                for ci, c in enumerate(row):
                    cell = t.cell(ri, ci); cell.text = ""
                    add_inline(cell.paragraphs[0], c)
                    for r in cell.paragraphs[0].runs:
                        r.font.size = Pt(11); r.bold = r.bold or ri == 0
            continue
        elif m := re.match(r"!\[(.*)\]\((.+)\)", line):
            img = md_path.parent / m.group(2)
            if not img.exists():
                p = doc.add_paragraph(); r = p.add_run(f"[Тут має бути скріншот: {m.group(1)} — файл reports/{m.group(2)}]")
                r.italic = True; r.font.color.rgb = RGBColor(0xC0, 0x30, 0x30)
                i += 1; continue
            pic = doc.add_paragraph(); pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pic.add_run().add_picture(str(img), width=Cm(16.5))
            cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_inline(cap, m.group(1))
            for r in cap.runs: r.font.size = Pt(12); r.italic = True
        elif m := re.match(r"(#+) (.*)", line):
            h = doc.add_heading(m.group(2), level=min(len(m.group(1)), 3))
            if len(m.group(1)) == 1: h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif line.startswith(">"):
            p = doc.add_paragraph(); r = p.add_run(line.lstrip("> ").replace("**", ""))
            r.italic = True; r.font.color.rgb = RGBColor(0xC0, 0x30, 0x30)
        elif re.match(r"\s*(-|\d+\.) ", line):
            style = "List Bullet" if line.strip().startswith("-") else "List Number"
            add_inline(doc.add_paragraph(style=style), re.sub(r"^\s*(-|\d+\.) ", "", line))
        elif line.strip() == "---":
            pass
        elif line.strip():
            add_inline(doc.add_paragraph(), line)
        i += 1
    out = md_path.with_suffix(".docx"); doc.save(out); print("docx:", out.name)

for f in sorted(pathlib.Path(__file__).resolve().parent.glob("LR*.md")):
    convert(f)
