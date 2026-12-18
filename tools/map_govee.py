"""Cartographie boîtier Govee → trame bandeau.

Pilote le boîtier en BLE (états connus) et, pour chaque état, demande une capture au sniffer ESP32
(firmware/sniffer-data sur COM4) : on lit les 15 pixels envoyés au bandeau.

Usage : python tools/map_govee.py <adresse BLE> [COM4] [fichier_sortie]
"""
import asyncio, re, sys, time, serial
from bleak import BleakClient
from ble_govee import pkt, seg_mask, WRITE_UUID, NOTIFY_UUID

addr = sys.argv[1]
port = sys.argv[2] if len(sys.argv) > 2 else "COM4"
out_path = sys.argv[3] if len(sys.argv) > 3 else "sniff-map.txt"
out = open(out_path, "w", encoding="utf-8")

def log(s=""):
    print(s, flush=True); out.write(s + "\n"); out.flush()

ser = serial.Serial(port, 115200, timeout=0.2)
time.sleep(2.0); ser.write(b"s"); time.sleep(0.5); ser.reset_input_buffer()   # stop auto-capture

def sniff(n_frames_wanted=1):
    ser.reset_input_buffer(); ser.write(b"c")
    t0 = time.time(); buf = ""
    while time.time() - t0 < 2.5:
        buf += ser.read(4000).decode("utf-8", "replace")
        if "plus long silence" in buf: break
    frames = re.findall(r"trame (\d+) : (\d+) bits[^\n]*\n\s*octets : ([0-9A-F |.]+)", buf)
    timing = re.search(r"T0H[^\n]*", buf)
    period = re.search(r"periode entre trames ~ ([\d.]+) ms", buf)
    res = []
    for _, nbits, octets in frames:
        b = [int(x, 16) for x in octets.replace("|", " ").split() if re.fullmatch(r"[0-9A-F]{2}", x)]
        res.append((int(nbits), b))
    return res, (timing.group(0) if timing else "?"), (period.group(1) if period else "?")

def fmt_px(b):
    # ordre BRG releve : octet0 = B, octet1 = R, octet2 = G  -> affiche R,G,B par pixel
    px = [b[i:i+3] for i in range(0, len(b) - 2, 3)]
    cells = []
    for p in px:
        if len(p) == 3:
            B, R, G = p
            cells.append(f"{R:02X}{G:02X}{B:02X}")
    return " ".join(cells)

async def main():
    notes = []
    async with BleakClient(addr, timeout=20) as c:
        await c.start_notify(NOTIFY_UUID, lambda _, d: notes.append(bytes(d)))
        async def send(*pkts, wait=1.2):
            for p in pkts:
                await c.write_gatt_char(WRITE_UUID, p, response=False); await asyncio.sleep(0.15)
            await asyncio.sleep(wait)
        def color_all(r, g, b): return pkt(0x33, 0x05, bytes([0x15, 0x01, r, g, b, 0, 0, 0, 0, 0]) + seg_mask(*range(1, 16)))
        def seg(n, r, g, b): return pkt(0x33, 0x05, bytes([0x15, 0x01, r, g, b, 0, 0, 0, 0, 0]) + seg_mask(n))
        def bright(n): return pkt(0x33, 0x04, bytes([n]))
        def show(label):
            good = []
            for attempt in range(4):
                frames, timing, period = sniff()
                good = [f for f in frames if f[0] == 360]
                if good: break
                time.sleep(0.3)
            if not frames: log(f"{label:38s} -> (pas de trame)"); return
            nbits, b = (good or frames)[0]
            log(f"{label:38s} -> {nbits:3d} bits | px(RRGGBB) : {fmt_px(b)}")

        log("# Cartographie boitier Govee H618A -> trame bandeau (ordre BRG decode en RRGGBB)  " + time.strftime("%Y-%m-%d %H:%M"))
        await send(pkt(0x33, 0x01, b"\x01"), bright(100), color_all(255, 0, 0)); show("ON, lum 100, rouge")
        _, timing, period = sniff(); log(f"timings : {timing} | periode {period} ms")

        log("\n## Luminosite (rouge plein)")
        for n in (100, 75, 50, 25, 10, 5, 1):
            await send(bright(n)); show(f"lum {n:3d}, rouge FF0000")
        await send(bright(100))

        log("\n## Couleurs (lum 100)")
        for name, (r, g, b) in [("vert", (0, 255, 0)), ("bleu", (0, 0, 255)), ("blanc", (255, 255, 255)), ("orange FF8000", (255, 128, 0)),
                                ("rouge 80", (128, 0, 0)), ("rouge 40", (64, 0, 0)), ("rouge 10", (16, 0, 0)), ("gris 808080", (128, 128, 128)),
                                ("magenta FF00FF", (255, 0, 255)), ("cyan 00FFFF", (0, 255, 255))]:
            await send(color_all(r, g, b)); show(f"{name}")

        log("\n## Segments (tout noir puis un segment)")
        await send(color_all(0, 0, 0)); show("tout noir")
        for n, (r, g, b), name in [(1, (255, 0, 0), "rouge"), (2, (0, 255, 0), "vert"), (3, (0, 0, 255), "bleu"), (8, (255, 255, 0), "jaune"), (15, (255, 255, 255), "blanc")]:
            await send(seg(n, r, g, b)); show(f"+ segment {n:2d} {name}")
        await send(color_all(0, 0, 0)); show("tout noir")
        await send(seg(1, 255, 0, 0), seg(2, 0, 255, 0), seg(3, 0, 0, 255)); show("seg 1 R, 2 V, 3 B")

        for sc in (1, 2, 3, 4, 5, 6, 7, 8):
            log(f"\n## Scene {sc} (8 trames espacees de ~0,25 s)")
            await send(pkt(0x33, 0x05, bytes([0x04, sc])), wait=2.0)
            for i in range(8): show(f"scene {sc}, trame {i}"); await asyncio.sleep(0.25)

        for mm in (1, 2, 3, 4):
            log(f"\n## Musique mode {mm} sensibilite 99 (8 trames)")
            await send(pkt(0x33, 0x05, bytes([0x13, mm, 0x63])), wait=2.0)
            for i in range(8): show(f"musique {mm}, trame {i}"); await asyncio.sleep(0.25)

        log("\n## Retour rouge")
        await send(color_all(255, 0, 0)); show("rouge FF0000")
        await c.stop_notify(NOTIFY_UUID)
    ser.write(b"a"); ser.close(); out.close()

asyncio.run(main())
