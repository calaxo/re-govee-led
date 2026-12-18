"""Aligne Hyperion sur la lumière « Ambilight » de l'ESP : nombre de LED + quel groupe regarde quel bord.

Usage :
    python tools/ambilight_layout.py "haut:1-15:top" "bas:23-34:bottom" [--smooth 400] [--bright 55]
Chaque argument = <bande>:<pixel début>-<pixel fin>:<bord>  avec bord ∈ top | bottom | left | right | all
(top = bord haut de l'écran balayé de gauche à droite, bottom = bord bas, all = moyenne de toute l'image).
L'ORDRE des arguments doit être celui des `segments` de la partition `ambilight` dans govee-bandeaux.yaml.
Met à jour : device.hardwareLedCount, leds (layout), smoothing, luminosité/gamma. Adresse et mot de passe : variables d'environnement HYPERION_HOST / HYPERION_PASSWORD.
"""
import json, os, socket, sys

HOST = os.environ.get("HYPERION_HOST", "192.0.2.10")   # adresse de votre serveur Hyperion
PORT = 19444
PASSWORD = os.environ.get("HYPERION_PASSWORD", "hyperion")   # défaut d'Hyperion : à changer chez vous
args, opts, it = [], {}, iter(sys.argv[1:])
for a in it:
    if a.startswith("--"): opts[a] = next(it, None)
    else: args.append(a)
smooth = int(opts.get("--smooth", 400)); bright = int(opts.get("--bright", 55))
if not args:
    print(__doc__); sys.exit(1)

def zones(n, edge):
    out = []
    for i in range(n):
        c = (i + 0.5) / n; w = min(0.15, 1.5 / n)          # fenêtre large + recouvrement = moins de flashs
        h0, h1 = round(max(0, c - w / 2), 4), round(min(1, c + w / 2), 4)
        if edge == "top":      out.append({"hmin": h0, "hmax": h1, "vmin": 0.0, "vmax": 0.4})
        elif edge == "bottom": out.append({"hmin": h0, "hmax": h1, "vmin": 0.6, "vmax": 1.0})
        elif edge == "left":   out.append({"hmin": 0.0, "hmax": 0.4, "vmin": h0, "vmax": h1})
        elif edge == "right":  out.append({"hmin": 0.6, "hmax": 1.0, "vmin": h0, "vmax": h1})
        else:                  out.append({"hmin": 0.0, "hmax": 1.0, "vmin": 0.0, "vmax": 1.0})
    return out

leds = []; desc = []
for a in args:
    strip, rng, edge = a.split(":")
    p0, p1 = [int(x) for x in rng.split("-")]
    leds += zones(p1 - p0 + 1, edge); desc.append(f"{strip} px {p0}-{p1} → {edge} ({p1-p0+1} LED)")
n = len(leds)

s = socket.create_connection((HOST, PORT), timeout=10); f = s.makefile("rwb")
def rpc(m):
    f.write((json.dumps(m) + "\n").encode()); f.flush()
    while True:
        r = json.loads(f.readline())
        if r.get("tan") == m["tan"]: return r
rpc({"command": "authorize", "subcommand": "login", "password": PASSWORD, "tan": 1})
cur = rpc({"command": "config", "subcommand": "getconfig", "tan": 2})["info"]["instances"][0]["settings"]
device = dict(cur["device"]); device["hardwareLedCount"] = n
sm = dict(cur.get("smoothing", {})); sm.pop("outputDelay", None); sm.update({"enable": True, "type": "linear", "time_ms": smooth, "updateFrequency": 25.0})
col = dict(cur.get("color", {})); adj = dict((col.get("channelAdjustment") or [{}])[0])
adj.update({"id": adj.get("id", "default"), "leds": adj.get("leds", "*"), "brightness": bright, "gammaRed": 2.2, "gammaGreen": 2.2, "gammaBlue": 2.2})
col["channelAdjustment"] = [adj]; col["imageToLedMappingType"] = "multicolor_mean"
for name, settings in [("device", {"device": device}), ("leds", {"leds": leds}), ("smoothing", {"smoothing": sm}), ("color", {"color": col})]:
    r = rpc({"command": "config", "subcommand": "setconfig", "config": {"instances": [{"id": 0, "settings": settings}]}, "tan": 3})
    print(f"{name:9s}: {'ok' if r.get('success') else r.get('errorData') or r.get('error')}")
s.close()
print(f"\nHyperion : {n} LED — " + " | ".join(desc) + f" — lissage {smooth} ms, luminosité {bright} %, gamma 2.2")
