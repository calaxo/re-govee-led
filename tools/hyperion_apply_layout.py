"""Applique un layout LED (JSON de tools/layout-editor.html) à Hyperion et résume ce qu'il contient.

Usage : python tools/hyperion_apply_layout.py <fichier.json>     (ou "-" pour lire stdin)
Le tableau doit avoir 90 entrées : LED 1-45 = bande haut, 46-90 = bande bas. Sauvegarde une copie dans
docs/exemples/hyperion-layout-courant.json.
"""
import json, os, shutil, socket, sys

HOST = os.environ.get("HYPERION_HOST", "192.0.2.10")   # adresse de votre serveur Hyperion
PORT = 19444
PASSWORD = os.environ.get("HYPERION_PASSWORD", "hyperion")   # défaut d'Hyperion : à changer chez vous
src = sys.argv[1] if len(sys.argv) > 1 else "-"
leds = json.load(sys.stdin if src == "-" else open(src, encoding="utf-8"))
assert isinstance(leds, list) and len(leds) == 90, f"attendu 90 entrées, reçu {len(leds)}"

def groups(seg):
    out, start = [], None
    for i, l in enumerate(seg + [{"hmax": 0}]):
        used = l.get("hmax", 0) > 0 or l.get("vmax", 0) > 0
        if used and start is None: start = i
        if not used and start is not None:
            a = seg[start]; edge = "bord haut" if a["vmin"] == 0 and a["vmax"] < 1 else "bord bas" if a["vmax"] == 1 and a["vmin"] > 0 else "zone"
            out.append(f"px {start+1}-{i} → {edge} ({i-start} LED, prof. {round((a['vmax']-a['vmin'])*100)} %)"); start = None
    return out or ["rien"]
print("haut :", " | ".join(groups(leds[:45])))
print("bas  :", " | ".join(groups(leds[45:])))

s = socket.create_connection((HOST, PORT), timeout=10); f = s.makefile("rwb")
def rpc(m):
    f.write((json.dumps(m) + "\n").encode()); f.flush()
    while True:
        r = json.loads(f.readline())
        if r.get("tan") == m["tan"]: return r
rpc({"command": "authorize", "subcommand": "login", "password": PASSWORD, "tan": 1})
r = rpc({"command": "config", "subcommand": "setconfig", "config": {"instances": [{"id": 0, "settings": {"leds": leds}}]}, "tan": 2})
print("Hyperion :", "ok" if r.get("success") else r.get("errorData") or r.get("error"))
s.close()
if r.get("success"):
    dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "ref", "hyperion-layout-courant.json")
    json.dump(leds, open(dst, "w"), separators=(",", ":")); print("copie :", os.path.relpath(dst))
