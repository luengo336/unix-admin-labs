"""Збирає звіти: підставляє вміст файлів замість {{file:шлях}}. Запуск: python reports/build.py"""
import re, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
for src in sorted((root / "reports" / "src").glob("*.md")):
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"\{\{file:(.+?)\}\}", lambda m: (root / m.group(1)).read_text(encoding="utf-8").rstrip(), text)
    out = root / "reports" / src.name
    out.write_text(text, encoding="utf-8")
    print("готово:", out.name)
