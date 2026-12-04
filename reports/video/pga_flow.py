import re


def node(p, t, last=False):
    loc = p.get_by_text(re.compile(r"^" + t + r"( ?\(\d+\))?$"))
    return loc.last if last else loc.first


def pgadmin_flow(p, shot_path=None):
    p.goto("http://localhost:5050/", wait_until="networkidle"); p.wait_for_timeout(3000)
    if not p.get_by_text("notes-db", exact=True).count():
        node(p, "Servers").click(); p.keyboard.press("ArrowRight"); p.wait_for_timeout(1500)
    if not node(p, "Databases").count():
        p.get_by_text("notes-db", exact=True).first.click(button="right"); p.wait_for_timeout(800)
        p.get_by_text("Connect Server", exact=True).first.click(); p.wait_for_timeout(1500)
        pw = p.locator("input[type=password]").first
        pw.click(); p.keyboard.type("notes", delay=120); p.wait_for_timeout(400); p.keyboard.press("Enter")
        node(p, "Databases").wait_for(timeout=15000); p.wait_for_timeout(1000)
    for t, last in (("Databases", False), ("notes", True), ("Schemas", False), ("public", False), ("Tables", False)):
        node(p, t, last).click(); p.keyboard.press("ArrowRight"); p.wait_for_timeout(1300)
    p.get_by_text("notes", exact=True).last.click(button="right"); p.wait_for_timeout(900)
    p.get_by_text(re.compile(r"^View/Edit Data")).first.hover(); p.wait_for_timeout(800)
    p.get_by_text("All Rows", exact=True).first.click(); p.wait_for_timeout(5000)
    if shot_path:
        p.screenshot(path=str(shot_path))
