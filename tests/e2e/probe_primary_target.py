"""Soldier Primary Target: an area weapon's HUD button toggles between Area Fire (2 actions, no MAP buttons)
and the sheet's ranged Strike (free action). Actor defaults to Epitaph (a soldier with Primary Target and a
stellar cannon); set SF2E_SMOKE_ACTOR to use another. Works on a temporary copy of that actor (shots spend ammo)
and deletes the copy, its token and the temporary combat afterwards; the source actor is never modified."""
import sys, os, json, base64
sys.path.insert(0, os.path.dirname(__file__))
from _foundry import *
WANT = os.environ.get("SF2E_SMOKE_ACTOR", "Epitaph")
OUT = os.environ.get("SF2E_SMOKE_OUT", "/tmp")
NOISE = ("hardware acceleration", "GL Driver Message", "GPU stall", "V1 Application framework")
with sync_playwright() as pw:
    b, pg, errors = join(pw)
    pg.wait_for_timeout(2000); errors.clear()
    res = pg.evaluate("""async (want) => {
        const sleep = ms => new Promise(r => setTimeout(r, ms));
        const T = (p, ms=6000) => Promise.race([p, sleep(ms).then(() => 'timeout')]);
        const U = await import('/modules/enhancedcombathud-sf2e/scripts/utils.js');
        const source = game.actors.getName(want);
        if (!source) return {error: 'no actor named ' + want, steps: []};
        const actor = await Actor.create({...source.toObject(), _id: undefined, name: source.name + ' (probe copy)', folder: null});
        const out = {actor: actor.name, steps: []};
        const ok = (name, pass, detail) => out.steps.push({name, pass: !!pass, detail});
        const weapon = actor.itemTypes.weapon.find(w => U.primaryTargetStrike(w));
        ok('area weapon with Primary Target found', weapon, weapon?.name);
        if (!weapon) { await actor.delete(); return out; }
        const loaded = weapon.system.subitems?.[0];//top the copy's magazine up so both shots can fire
        if (loaded) await weapon.update({'system.subitems': [{...loaded, system: {...loaded.system, quantity: weapon.system.ammo?.capacity || 8}}]});
        else ok('copy has ammo loaded in the area weapon', false, 'load the source actor weapon first');
        const scene = game.scenes.active;
        const td = await actor.getTokenDocument({x: scene.dimensions.sceneX + 500, y: scene.dimensions.sceneY + 300});
        const [tok] = await scene.createEmbeddedDocuments('Token', [td.toObject()]); await sleep(1000);
        await actor.setFlag('enhancedcombathud', 'weaponSets', {1: {primary: weapon.uuid, secondary: null}});
        await actor.setFlag('enhancedcombathud', 'activeSet', 1).catch(() => {});
        const bind = async () => {
            canvas.tokens.get(tok.id).control({releaseOthers: true}); ui.ARGON.toggle(true);
            for (let i = 0; i < 60 && !(ui.ARGON._actor?.id === actor.id && ui.ARGON.components.weaponSets); i++) await sleep(250);
            await sleep(1500);
            return ui.ARGON.itemButtons.find(b => b.isWeaponSet && b.item?.id === weapon.id);
        };
        const btnInfo = btn => ({
            toggle: !!btn?.element.querySelector('.fa-crosshairs'),
            toggleGreyed: btn?.element.querySelector('.fa-crosshairs')?.closest('[style*="grayscale"], .greyed') ? true : undefined,
            mapButtons: btn?.element.querySelectorAll('.specialAction.titleoverride').length,
            action: U.connectedsettingAction(weapon)?.type, variants: U.connectedsettingAction(weapon)?.variants?.map(v => v.label),
            cost: U.actioninfo(weapon)});
        const click = async btn => {
            const main = ui.ARGON.components.main[0]; main.currentActions = 3; if (main.currentActions !== 3) return {error: 'action counter not settable', value: main.currentActions};
            const before = game.messages.size;
            const ev = new MouseEvent('click'); Object.defineProperty(ev, 'target', {value: btn.element});
            const done = btn._onLeftClick(ev); await sleep(1500);
            for (let k = 0; k < 10; k++) {//the strike opens the system's CheckModifiersDialog (v1): press its Roll button
                const rollBtn = [...document.querySelectorAll('.roll-modifiers-dialog button')].find(b => /roll/i.test(b.textContent));
                if (rollBtn) { rollBtn.click(); break; } await sleep(300); }
            await T(done, 8000); await sleep(1500);
            const msg = game.messages.contents.at(-1);
            return {actionsLeft: main.currentActions, newMessages: game.messages.size - before, lastFlavor: msg?.flavor?.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim().slice(0, 160), rollType: msg?.flags?.[game.system.id]?.context?.type};
        };
        const combat = await Combat.create({scene: scene.id, active: true});
        await combat.createEmbeddedDocuments('Combatant', [{tokenId: tok.id, sceneId: scene.id, actorId: actor.id, initiative: 20}]);
        await combat.startCombat(); await sleep(1500);
        try {
        let btn = await bind();
        ok('cannon button in weapon set', btn);
        let i = btnInfo(btn); out.areaMode = i;
        ok('area mode: toggle shown', i.toggle);
        ok('area mode: main action is area-fire', U.areaAttackTypes.includes(i.action), i.action);
        ok('area mode: costs 2 actions', i.cost.actionType.value === 'action' && i.cost.actions.value === 2, i.cost);
        ok('area mode: no MAP buttons', i.mapButtons === 0, i.mapButtons);
        out.areaClick = await click(btn);
        ok('area click: 2 actions spent', out.areaClick.actionsLeft === 1, out.areaClick);
        await weapon.setFlag('enhancedcombathud-sf2e', 'primary-target', true);
        btn = await bind(); i = btnInfo(btn); out.strikeMode = i;
        ok('strike mode: action is strike with MAP variants', i.action === 'strike' && i.variants?.length === 3, i.variants);
        ok('strike mode: free action', i.cost.actionType.value === 'free', i.cost);
        ok('strike mode: MAP buttons present', i.mapButtons === 2, i.mapButtons);
        out.strikeClick = await click(btn);
        ok('strike click: posts an attack roll', out.strikeClick.newMessages >= 1 && out.strikeClick.rollType === 'attack-roll', out.strikeClick);
        ok('strike click: no actions spent', out.strikeClick.actionsLeft === 3, out.strikeClick.actionsLeft);
        } finally {
        await combat.delete();
        await scene.deleteEmbeddedDocuments('Token', [tok.id]);
        await actor.delete();
        }
        return out;
    }""", WANT)
    print(json.dumps(res, indent=1, default=str)[:6000])
    steps = res.get("steps", [])
    print(f"{sum(s['pass'] for s in steps)}/{len(steps)} passed")
    data = pg.context.new_cdp_session(pg).send("Page.captureScreenshot", {"format": "png"})["data"]
    open(f"{OUT}/sf2e_primary_target.png", "wb").write(base64.b64decode(data))
    print("errors:", json.dumps([e[:400] for e in errors if not any(n in e for n in NOISE)], indent=1))
    b.close()
