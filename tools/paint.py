"""Peint des zones sur une bande via Home Assistant (action esphome.govee_bandeaux_paint).

Usage :
    python tools/paint.py haut "1-12:FF8000,13-45:5000FF"
    python tools/paint.py bas  "1-45:000000"                 # tout noir
    python tools/paint.py reperes haut|bas                   # effet Repères : 1=rouge, x5=bleu, x10=vert, 45=blanc
    python tools/paint.py off                                # éteint les deux bandes
Plages de pixels 1..45 inclus, couleur RRGGBB. Ce qui n'est pas cité reste noir.
Jeton HA (jeton d'accès longue durée) : fichier désigné par HA_TOKEN_FILE, sinon .secrets/ha_token (ignoré par git). Adresse : HA_URL.
"""
import json, os, sys, urllib.request

here = os.path.dirname(os.path.abspath(__file__))
HA = os.environ.get("HA_URL", "http://192.0.2.10:8123")   # adresse de votre Home Assistant
tok = open(os.environ.get("HA_TOKEN_FILE", os.path.join(here, "..", ".secrets", "ha_token"))).read().strip()

def call(path, data=None):
    req = urllib.request.Request(HA + path, data=json.dumps(data).encode() if data is not None else None,
                                 method="POST" if data is not None else "GET",
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")

ENT = {"haut": "light.bandeaux_led_bande_haut", "bas": "light.bandeaux_led_bande_bas"}
a = sys.argv[1:]
if not a:
    print(__doc__); sys.exit(1)
if a[0] == "off":
    for e in ENT.values(): call("/api/services/light/turn_off", {"entity_id": e})
    print("les deux bandes éteintes")
elif a[0] == "reperes":
    strip = a[1] if len(a) > 1 else "haut"
    call("/api/services/light/turn_on", {"entity_id": ENT[strip], "effect": "Repères", "brightness_pct": 40})
    print(f"{strip} : effet Repères (1 rouge, multiples de 5 bleu, de 10 vert, 45 blanc)")
else:
    strip, spec = a[0], a[1]
    call("/api/services/esphome/govee_bandeaux_paint", {"strip": strip, "spec": spec})
    print(f"{strip} ← {spec}")
