"""sf2e weapon fire modes through the HUD, on a throwaway actor in a temporary combat (deleted afterwards):
area weapons (Area Fire, 2 actions, save-DC tooltip), grenades (Area Fire, 1 action), automatic weapons
(Strike <-> Auto-Fire toggle), Primary Target on an automatic weapon (free Strike), and reload through the
ammo select (fills the magazine, costs the weapon's Reload value)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from _foundry import *
NOISE = ("hardware acceleration", "GL Driver Message", "GPU stall", "V1 Application framework")
with sync_playwright() as pw:
    b, pg, errors = join(pw)
    pg.wait_for_timeout(2000); errors.clear()
    res = pg.evaluate("""async () => {
        const sleep = ms => new Promise(r => setTimeout(r, ms));
        const T = (p, ms=6000) => Promise.race([p, sleep(ms).then(() => 'timeout')]);
        const U = await import('/modules/enhancedcombathud-sf2e/scripts/utils.js');
        const pack = game.packs.get('sf2e.equipment'); const idx = await pack.getIndex();
        const get = async n => { const e = idx.find(e => e.name === n); if (!e) throw new Error('missing ' + n); return (await pack.getDocument(e._id)).toObject(); };
        const out = {steps: []}; const ok = (name, pass, detail) => out.steps.push({name, pass: !!pass, detail});
        const scene = game.scenes.active;
        const actor = await Actor.create({name: 'zz probe fire modes', type: 'character'});
        let tok, combat, npc, ntok;
        try {
          const docs = [];
          for (const n of ['Scattergun', 'Machine Gun', 'Frost Grenade (Commercial)']) { const o = await get(n); o.system.equipped = {carryType: 'held', handsHeld: 2}; if (/Grenade/.test(n)) o.system.quantity = 3; docs.push(o); }
          const ammo = await get('Projectile Ammo'); ammo.system.quantity = 60; docs.push(ammo);
          await actor.createEmbeddedDocuments('Item', docs);
          const W = n => actor.itemTypes.weapon.find(w => w.name.endsWith(n));
          const td = await actor.getTokenDocument({x: scene.dimensions.sceneX + 600, y: scene.dimensions.sceneY + 500});
          [tok] = await scene.createEmbeddedDocuments('Token', [td.toObject()]);
          combat = await Combat.create({scene: scene.id, active: true});
          await combat.createEmbeddedDocuments('Combatant', [{tokenId: tok.id, sceneId: scene.id, actorId: actor.id, initiative: 20}]);
          await combat.startCombat(); await sleep(1000);
          const bindTo = async w => {
            await actor.setFlag('enhancedcombathud', 'weaponSets', {1: {primary: w.uuid, secondary: null}});
            canvas.tokens.get(tok.id).control({releaseOthers: true}); ui.ARGON.toggle(true);
            for (let i = 0; i < 40 && ui.ARGON._actor?.id !== actor.id; i++) await sleep(250);
            await ui.ARGON.refresh?.(); await sleep(1500);
            return ui.ARGON.itemButtons.find(b => b.isWeaponSet && b.item?.id === w.id);
          };
          const tip = async btn => { const t = await T(btn.getTooltipData()); return (t?.details ?? []).map(d => `${d.label}: ${String(d.value).replace(/<[^>]+>/g, '')}`); };
          const click = async btn => {
            const main = ui.ARGON.components.main[0]; main.currentActions = 3; const before = game.messages.size;
            const ev = new MouseEvent('click'); Object.defineProperty(ev, 'target', {value: btn.element});
            const done = btn._onLeftClick(ev); await sleep(1500);
            for (let k = 0; k < 10; k++) { const r = [...document.querySelectorAll('.roll-modifiers-dialog button')].find(b => /roll/i.test(b.textContent)); if (r) { r.click(); break; } await sleep(300); }
            await T(done, 8000); await sleep(1500);
            const msg = game.messages.contents.at(-1);
            return {actionsLeft: main.currentActions, newMessages: game.messages.size - before, type: msg?.flags?.[game.system.id]?.context?.type, flavor: msg?.flavor?.replace(/<[^>]+>/g, ' ').replace(/\\s+/g, ' ').trim().slice(0, 80)};
          };
          const icons = btn => [...btn.element.querySelectorAll('i')].map(i => i.className);
          const mapBtns = btn => btn.element.querySelectorAll('.specialAction.titleoverride').length;

          // reload through the HUD ammo select (scattergun: capacity 4, reload 1; machine gun: capacity 20, reload 2)
          for (const [n, cap, cost] of [['Scattergun', 4, 1], ['Machine Gun', 20, 2]]) {
            const btn = await bindTo(W(n)); ui.ARGON.components.main[0].currentActions = 3;
            const sel = btn.element.querySelector('select'); const pa = actor.itemTypes.ammo.find(a => a.name === 'Projectile Ammo');
            sel.value = pa.id; sel.onchange(); await sleep(2500);
            const loaded = U.loadedAmmo(W(n)).reduce((t, a) => t + a.quantity, 0);
            ok(`${n}: HUD reload fills the magazine`, loaded === cap, loaded);
            ok(`${n}: reload costs Reload ${cost}`, ui.ARGON.components.main[0].currentActions === 3 - cost, ui.ARGON.components.main[0].currentActions);
          }

          // area weapon
          let btn = await bindTo(W('Scattergun')); let t = await tip(btn);
          ok('scattergun tooltip: no NaN / MAP', !t.some(l => /NaN|MAP/.test(l)), t);
          ok('scattergun tooltip: Area Fire DC and area', t.some(l => /^Area Fire: DC \\d+/.test(l)) && t.some(l => /^Area: /.test(l)), t);
          ok('scattergun: no MAP buttons, no auto-fire toggle', mapBtns(btn) === 0 && !icons(btn).some(c => c.includes('fa-burst')), icons(btn));
          let c = await click(btn);
          ok('scattergun click: Area Fire, 2 actions', c.type === 'area-fire' && c.actionsLeft === 1, c);

          // grenade
          btn = await bindTo(W('Frost Grenade (Commercial)')); t = await tip(btn);
          ok('grenade tooltip: DC, no NaN', t.some(l => /DC \\d+/.test(l)) && !t.some(l => /NaN|MAP/.test(l)), t);
          const gq = W('Frost Grenade (Commercial)').quantity;
          c = await click(btn);
          ok('grenade click: 1 action', c.type === 'area-fire' && c.actionsLeft === 2, c);
          out.grenadeQuantity = [gq, W('Frost Grenade (Commercial)')?.quantity ?? 0];

          // automatic weapon
          const mg = W('Machine Gun');
          btn = await bindTo(mg);
          ok('machine gun: auto-fire toggle shown', icons(btn).some(c => c.includes('fa-burst')), icons(btn));
          ok('machine gun: normal Strike by default, MAP buttons', U.connectedsettingAction(mg)?.type === 'strike' && mapBtns(btn) === 2, mapBtns(btn));
          c = await click(btn);
          ok('machine gun Strike: attack roll, 1 action', c.type === 'attack-roll' && c.actionsLeft === 2, c);
          await mg.setFlag('enhancedcombathud-sf2e', 'auto-fire', true);
          btn = await bindTo(mg); t = await tip(btn);
          ok('auto-fire mode: action, cost 2, no MAP', U.connectedsettingAction(mg)?.type === 'auto-fire' && U.actioninfo(mg).actions.value === 2 && mapBtns(btn) === 0, U.actioninfo(mg));
          ok('auto-fire tooltip: DC, no NaN/MAP', !t.some(l => /NaN|MAP/.test(l)) && t.some(l => /DC \\d+/.test(l)), t);
          c = await click(btn);
          ok('auto-fire click: Auto-Fire card, 2 actions', c.type === 'auto-fire' && c.actionsLeft === 1, c);

          // Primary Target on the automatic weapon
          const pt = await (await game.packs.get('sf2e.class-features').getDocument('oFwbBK5c2yk1FD0c')).toObject();
          await actor.createEmbeddedDocuments('Item', [pt]); await sleep(500);
          btn = await bindTo(mg);
          ok('PT: crosshairs and burst toggles both shown', icons(btn).some(c => c.includes('fa-crosshairs')) && icons(btn).some(c => c.includes('fa-burst')), icons(btn));
          await mg.update({'flags.enhancedcombathud-sf2e': {'primary-target': true, 'auto-fire': false}});
          btn = await bindTo(mg);
          ok('PT on automatic weapon: free Strike', U.connectedsettingAction(mg)?.type === 'strike' && U.actioninfo(mg).actionType.value === 'free', U.actioninfo(mg));
          c = await click(btn);
          ok('PT Strike click: attack roll, no actions', c.type === 'attack-roll' && c.actionsLeft === 3, c);
          // NPCs: an Area Fire attack (Veskarium Paratrooper's Flamethrower) and a plain Strike attack for comparison
          const bp = game.packs.get('sf2e.guilt-of-the-grave-world-bestiary'); const bidx = await bp.getIndex();
          const npcSrc = await bp.getDocument(bidx.find(e => e.name === 'Veskarium Paratrooper')._id);
          npc = await Actor.create({...npcSrc.toObject(), _id: undefined, name: 'zz probe npc', folder: null});
          const ntd = await npc.getTokenDocument({x: scene.dimensions.sceneX + 700, y: scene.dimensions.sceneY + 500});
          [ntok] = await scene.createEmbeddedDocuments('Token', [ntd.toObject()]);
          await combat.createEmbeddedDocuments('Combatant', [{tokenId: ntok.id, sceneId: scene.id, actorId: npc.id, initiative: 10}]);
          canvas.tokens.get(ntok.id).control({releaseOthers: true}); ui.ARGON.toggle(true);
          for (let i = 0; i < 40 && ui.ARGON._actor?.id !== npc.id; i++) await sleep(250); await sleep(1500);
          const flame = npc.itemTypes.melee.find(m => m.name === 'Flamethrower');
          ok('NPC flamethrower: Area Fire costs 2', U.actioninfo(flame).actions.value === 2, U.actioninfo(flame));
          const npcTips = {};
          for (const m of npc.itemTypes.melee) {
            const td2 = await T(U.getTooltipDetails(m)); npcTips[m.name] = (td2?.details ?? []).map(d => `${d.label}: ${String(d.value).replace(/<[^>]+>/g, '')}`);
          }
          out.npcTooltips = npcTips;
          ok('NPC tooltips: no NaN', !JSON.stringify(npcTips).includes('NaN'), npcTips);
        } catch (e) { out.error = String(e.stack ?? e); }
        finally {
          if (combat) await combat.delete();
          if (tok) await scene.deleteEmbeddedDocuments('Token', [tok.id]);
          if (ntok) await scene.deleteEmbeddedDocuments('Token', [ntok.id]);
          if (npc) await npc.delete();
          await actor.delete();
        }
        return out;
    }""")
    print(json.dumps(res, indent=1, default=str)[:8000])
    steps = res.get("steps", [])
    print(f"{sum(s['pass'] for s in steps)}/{len(steps)} passed")
    print("errors:", json.dumps([e[:400] for e in errors if not any(n in e for n in NOISE)], indent=1))
    b.close()
