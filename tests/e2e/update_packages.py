"""Install/update packages on the smoke server through Foundry's own installer (world must be down).
Usage: update_packages.py <type>:<id>=<manifest-url> ...   Needs ~/.config/wfvtt-smoke sourced."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from playwright.sync_api import sync_playwright
from _setup_admin import setup_page
specs = []
for a in sys.argv[1:]:
    kind_id, manifest = a.split("=", 1); kind, pid = kind_id.split(":", 1); specs.append([kind, pid, manifest])
with sync_playwright() as pw:
    b, pg = setup_page(pw)
    pg.set_default_timeout(600000)
    for kind, pid, manifest in specs:
        r = pg.evaluate("""async ([type, id, manifest]) => {
            try { const p = await game.installPackage({type, id, manifest}); return {ok: true, id: p?.id, version: p?.version}; }
            catch (e) { return {ok: false, error: String(e)}; } }""", [kind, pid, manifest])
        print(kind, pid, json.dumps(r)); sys.stdout.flush()
    b.close()
