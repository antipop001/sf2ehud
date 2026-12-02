"""Argon 5.1.0 conditions tab: renders on sf2e, shows valued-condition levels, and steps them.
Drives the tab's own toggle path (left click = +1, right click = -1) and reads the rendered level badge.
Leaves the actor with no conditions it did not start with."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from _foundry import *
WANT = os.environ.get('SF2E_SMOKE_ACTOR', '')
NOISE = ("hardware acceleration", "GL Driver Message", "GPU stall", "V1 Application framework")
with sync_playwright() as pw:
    b, pg, errors = join(pw)
    pg.wait_for_timeout(2000); errors.clear()
    r = pg.evaluate("""async (want) => {
        const sleep = ms => new Promise(r => setTimeout(r, ms));
        const actor = game.actors.find(a => a.type === 'character' && (!want || a.name === want));
        canvas.tokens.placeables.find(t => t.actor?.id === actor.id).control({releaseOthers: true});
        ui.ARGON.toggle(true);
        for (let i = 0; i < 60 && !(ui.ARGON._actor?.id === actor.id && ui.ARGON.components.drawer); i++) await sleep(250);
        await sleep(1500);
        const drawer = ui.ARGON.components.drawer, out = {actor: actor.name, argon: game.modules.get('enhancedcombathud').version,
            statusEffectsIsArray: Array.isArray(CONFIG.statusEffects)};
        const startConds = actor.conditions.active.map(c => c.slug);
        await drawer.render();
        out.tabs = (drawer._categories ?? []).map(c => game.i18n.localize(c.title));
        const condCat = (drawer._categories ?? []).find(c => c.title === 'enhancedcombathud.hud.conditions.name');
        const buttons = condCat?.categories?.[0]?.buttons ?? [];
        out.conditionButtons = buttons.length;
        out.renderedToggles = drawer.element?.querySelectorAll('.drawer-toggle').length ?? 0;
        const byLabel = slug => buttons.find(btn => btn._label === game.i18n.localize(CONFIG.statusEffects[slug].name));
        const badge = btn => btn.element?.querySelector('.drawer-toggle-level')?.textContent ?? null;
        const state = slug => ({value: actor.getCondition(slug)?.value ?? (actor.hasCondition(slug) ? 'on' : 'off')});
        const steps = [];
        const step = async (slug, delta) => {
            const btn = byLabel(slug); await btn.toggle(new Event('click'), delta); await sleep(900); await btn.render(); await sleep(200);
            steps.push({slug, delta, actor: state(slug).value, level: btn.level?.value ?? null, active: btn.active, badge: badge(btn)});
        };
        for (const [slug, d] of [['frightened', 1], ['frightened', 1], ['frightened', -1], ['frightened', -1], ['prone', 1], ['prone', 1], ['prone', 1], ['prone', -1]]) await step(slug, d);
        out.steps = steps;
        // clean up anything this probe added
        for (const c of actor.conditions.active) if (!startConds.includes(c.slug)) await actor.decreaseCondition(c.slug, {forceRemove: true});
        out.endConds = actor.conditions.active.map(c => c.slug);
        // the rest of the drawer still works
        out.skillButtons = (drawer._categories?.[0]?.categories ?? []).map(c => (c.buttons ?? []).length);
        return out;
    }""", WANT)
    print(json.dumps(r, indent=1))
    print("errors:", json.dumps([e[:300] for e in errors if not any(n in e for n in NOISE)], indent=1))
    b.close()
