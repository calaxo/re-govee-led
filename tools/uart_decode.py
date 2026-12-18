"""Décode un log UART du module WiFi Govee (RTL8720CF) capturé avec uart_sniff.py.

Sort, dans l'ordre du log :
- les commandes cloud reçues (MQTT `Receive Message` → cmd + paquets base64 décodés)
- les trames UART BLE<->WiFi (`uart recv:` → type, payload, paquets AA/33 annotés)
- les lignes d'état (`report_flag`, `pactType…mode:`)

Usage : python tools/uart_decode.py fichier.txt [--raw]
"""
import re, sys, json, base64

path = sys.argv[1]
RAW = "--raw" in sys.argv
txt = open(path, encoding="utf-8", errors="replace").read()

# --- annotateur de paquets 20 octets style BLE Govee -----------------------
def annot_pkt(p: bytes) -> str:
    if len(p) < 2:
        return p.hex(" ")
    h, c = p[0], p[1]
    body = p[2:-1]
    tag = ""
    if h == 0xAA:      # requête d'état / réponse (lecture)
        tag = {0x05: "MODE(état)", 0x11: "?11", 0x12: "?12", 0x23: "?23",
               0xA3: "SEG-header", 0xA5: "SEG-colors", 0x01: "POWER(état)", 0x04: "BRIGHT(état)"}.get(c, f"cmd 0x{c:02X}")
    elif h == 0x33:    # écriture (commande)
        tag = {0x01: "POWER", 0x04: "BRIGHTNESS", 0x05: "MODE/COLOR", 0x06: "?06", 0x0A: "?0A",
               0x11: "?11", 0x12: "?12", 0x23: "?23", 0xA3: "SEG-header", 0xA5: "SEG-colors"}.get(c, f"cmd 0x{c:02X}")
    detail = ""
    if h == 0xA3:      # transfert multi-paquets (scène DIY, données) : A3 00 = début, A3 nn = suite, A3 FF = fin
        tag = {0x00: "DATA-start", 0xFF: "DATA-end"}.get(c, f"DATA-part{c}")
        return f"{h:02X} {c:02X} [{tag}] {p[2:-1].hex(' ')}"
    if h not in (0xAA, 0x33):
        return p.hex(" ")
    if c == 0x05 and len(body) >= 1:
        sub = body[0]
        subs = {0x01: "music(ancien)", 0x02: "color(manual)", 0x04: "scene", 0x0A: "DIY", 0x0B: "segment", 0x13: "MUSIC(mode,sensib.)", 0x15: "segment-color"}
        detail = f" sub=0x{sub:02X}({subs.get(sub,'?')}) data={body[1:].hex(' ')}"
    elif c == 0xA5:
        segs = [body[1+4*k:5+4*k] for k in range(3)]
        detail = f" groupe={body[0]} segments=" + " | ".join(f"lum={x[0]} rgb={x[1:].hex()}" for x in segs if len(x) == 4)
    else:
        detail = f" data={body.hex(' ')}"
    return f"{h:02X} {c:02X} [{tag}]{detail}"

def split_pkts(payload: bytes):
    """Découpe une suite de paquets 20 octets commençant par AA ou 33."""
    out = []
    i = 0
    while i + 20 <= len(payload) and payload[i] in (0xAA, 0x33, 0xA3):
        out.append(payload[i:i+20]); i += 20
    return out, payload[i:]

# --- 1) trames UART -------------------------------------------------------
frames = []
for m in re.finditer(r"uart recv:((?:0x[0-9a-fA-F]{1,2} ?)+)", txt):
    b = bytes(int(x, 16) for x in m.group(1).split())
    frames.append((m.start(), b))

# --- 2) messages cloud reçus ---------------------------------------------
cloud = []
for m in re.finditer(r"Receive Message With topicName:\[[^\]]*\], payload_len\[\d+\],payload:\[(\{.*?\})\]\n", txt, re.S):
    try:
        j = json.loads(m.group(1))
    except Exception:
        continue
    cloud.append((m.start(), j))

# --- 3) états ---------------------------------------------------------------
states = [(m.start(), m.group(0).strip()) for m in re.finditer(r"(?:report_flag is \d,?|pactType:\d,pactCode:\d, )[^\n]*", txt)]
pubs = [(m.start(), m.group(1)) for m in re.finditer(r'publish packetID=0\|topicName=GA/[0-9a-f]+\|payload=(\{.*?\})\n', txt)]

events = []
for pos, b in frames:
    if len(b) < 8:
        continue
    ln = b[2] | (b[3] << 8); cc = b[6]; pl = b[7:7+ln]
    pk, rest = split_pkts(pl)
    s = f"UART  cmd=0x{cc:02X} len={ln}"
    if pk:
        s += "\n" + "\n".join("        " + annot_pkt(p) for p in pk)
        if rest: s += f"\n        reste: {rest.hex(' ')}"
    else:
        s += f" payload={pl.hex(' ')}"
    events.append((pos, s))
for pos, j in cloud:
    msg = j.get("msg", {})
    cmd = msg.get("cmd"); data = msg.get("data")
    s = f"CLOUD cmd={cmd}"
    if isinstance(data, dict) and "command" in data:
        for b64 in data["command"]:
            try:
                p = base64.b64decode(b64)
                s += "\n        " + annot_pkt(p)
            except Exception:
                s += f"\n        {b64}"
    elif data is not None:
        s += f" data={json.dumps(data, ensure_ascii=False)[:300]}"
    events.append((pos, s))
for pos, s in states:
    events.append((pos, "ETAT  " + s[:200]))
for pos, p in pubs:
    try:
        j = json.loads(p)
        st = j.get("state", {}); cmd = j.get("cmd")
        if cmd in ("status", "colorwc", "brightness", "turn", "mode", "ptReal", "pt"):
            events.append((pos, f"PUB   cmd={cmd} state={json.dumps(st, ensure_ascii=False)[:250]}"))
    except Exception:
        pass

events.sort()
last = None
for pos, s in events:
    if s == last:  # dédoublonne les répétitions strictes consécutives
        continue
    last = s
    print(f"@{pos:07d} {s}")
print(f"\n{len(frames)} trames UART, {len(cloud)} messages cloud, {len(states)} lignes d'état")
