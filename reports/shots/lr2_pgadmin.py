def _fill_password(pg):
    pw = pg.locator("input[type=password]")
    for _ in range(10):
        if pw.count() and pw.first.is_visible():
            pw.first.fill("notes")
            pg.get_by_role("button", name="OK").click()
            pg.wait_for_timeout(3000)
            return
        pg.wait_for_timeout(700)


def _expand(pg, text, nth=0):
    """Розгорнути вузол дерева Object Explorer за текстом."""
    import re
    node = pg.get_by_text(re.compile(r"^" + re.escape(text) + r"( ?\(\d+\))?$")).nth(nth)
    node.click()
    pg.keyboard.press("ArrowRight")
    pg.wait_for_timeout(1500)


def pgadmin(pg):
    """pgAdmin: підключитися до notes-db, розгорнути дерево до таблиці notes і відкрити її дані."""
    pg.wait_for_timeout(4000)
    if not pg.get_by_text("notes-db", exact=True).count():
        _expand(pg, "Servers")
    _expand(pg, "notes-db")
    _fill_password(pg)
    for t in ("Databases", "notes", "Schemas", "public", "Tables"):
        _expand(pg, t)
    pg.screenshot(path="dbg_tree.png")
    # таблиця notes — останній вузол з текстом "notes" у дереві
    pg.get_by_text("notes", exact=True).last.click()
    pg.wait_for_timeout(800)
    pg.locator("button[aria-label*='View Data'], [title*='View Data']").first.click()
    pg.wait_for_timeout(6000)
