"""Pilote la lumière ESPHome par l'API native (celle qu'utilise Home Assistant) — test sans HA.

Usage (depuis la racine du dépôt, dossier esphome, avec le venv) :
    .venv\\Scripts\\python ..\\tools\\esphome_api_test.py [ip=192.0.2.230] [scenario]
scenario : "demo" (défaut : rouge, bleu, vert, arc-en-ciel, flux UDP 15 s, retour rouge)
         | "off" | "rgb RRGGBB" | "effect <nom>" | "list"
La clé API est lue dans esphome/secrets.yaml.
"""
import asyncio, inspect, os, re, subprocess, sys
import aioesphomeapi

here = os.path.dirname(os.path.abspath(__file__))
secrets = os.path.join(here, "..", "esphome", "secrets.yaml")
key = re.search(r'api_key: "([^"]+)"', open(secrets, encoding="utf-8").read()).group(1)
ip = sys.argv[1] if len(sys.argv) > 1 else "192.0.2.230"
sc = sys.argv[2:] or ["demo"]

async def main():
    cli = aioesphomeapi.APIClient(ip, 6053, None, noise_psk=key)
    await cli.connect(login=True)
    info = await cli.device_info(); print(f"connecté à {info.name} (ESPHome {info.esphome_version})")
    ents, _ = await cli.list_entities_services()
    lights = [e for e in ents if isinstance(e, aioesphomeapi.LightInfo)]
    for l in lights: print(f"lumière {l.object_id!r} : effets {l.effects}")
    light = lights[0]
    async def cmd(**kw):
        r = cli.light_command(key=light.key, **kw)
        if inspect.isawaitable(r): await r
    if sc[0] == "list": pass
    elif sc[0] == "off": await cmd(state=False)
    elif sc[0] == "rgb":
        v = int(sc[1], 16); await cmd(state=True, effect="None", rgb=((v >> 16 & 255) / 255, (v >> 8 & 255) / 255, (v & 255) / 255))
    elif sc[0] == "effect": await cmd(state=True, effect=" ".join(sc[1:]))
    else:
        for name, rgb in [("rouge", (1, 0, 0)), ("bleu", (0, 0, 1)), ("vert", (0, 1, 0))]:
            await cmd(state=True, brightness=0.5, effect="None", rgb=rgb); print("->", name); await asyncio.sleep(4)
        await cmd(state=True, effect="Arc-en-ciel"); print("-> Arc-en-ciel 6 s"); await asyncio.sleep(6)
        await cmd(state=True, effect="Flux WLED UDP"); print("-> Flux WLED UDP : 15 s à 30 img/s"); await asyncio.sleep(0.5)
        p = subprocess.run([sys.executable, os.path.join(here, "wled_udp_test.py"), ip, "45", "30", "15"], capture_output=True, text=True)
        print(p.stdout.strip())
        await cmd(state=True, effect="None", rgb=(1, 0, 0)); print("-> rouge fixe")
    await cli.disconnect()

asyncio.run(main())
