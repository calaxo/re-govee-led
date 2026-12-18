"""Test de charge BLE : à quelle cadence le boîtier Govee sature-t-il ?

Pour chaque palier d'intervalle entre paquets, ouvre une connexion, envoie N écritures de segment
(couleur qui tourne), compte les acks (notifications 33 05 00…), mesure la latence des acks, détecte
une déconnexion, puis relit les 15 segments (AA A5) pour vérifier que le DERNIER état envoyé est bien
appliqué.

Usage : python tools/ble_stress.py <adresse> [n_paquets=60] [intervalles_ms=100,50,25,10,5,2,0]
"""
import asyncio, sys, time, colorsys
from bleak import BleakClient
from ble_govee import pkt, seg_mask, WRITE_UUID, NOTIFY_UUID

addr = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 60
INTERVALS = [float(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "100,50,25,10,5,2,0").split(",")]
ZERO = bytes([0])


def hue_rgb(h):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1, 1)
    return int(r * 255), int(g * 255), int(b * 255)


async def palier(iv):
    acks = []
    segs_read = {}
    disc = {"t": None}

    def on_notify(_, d):
        d = bytes(d)
        acks.append((time.perf_counter(), d))
        if d[0] == 0xAA and d[1] == 0xA5:
            segs_read[d[2]] = [tuple(d[3 + 4 * k:7 + 4 * k]) for k in range(3)]

    def on_disc(_):
        disc["t"] = time.perf_counter()

    async with BleakClient(addr, timeout=20, disconnected_callback=on_disc) as c:
        await c.start_notify(NOTIFY_UUID, on_notify)
        await c.write_gatt_char(WRITE_UUID, pkt(0xAA, 0x01), response=False)
        await asyncio.sleep(0.5)
        sent = []
        err = None
        t0 = time.perf_counter()
        for i in range(N):
            seg = (i % 15) + 1
            rgb = hue_rgb(i / N + iv / 1000)
            p = pkt(0x33, 0x05, bytes([0x15, 0x01, *rgb, 0, 0, 0, 0, 0]) + seg_mask(seg))
            try:
                await c.write_gatt_char(WRITE_UUID, p, response=False)
            except Exception as e:
                err = f"écriture refusée au paquet {i} ({e})"
                break
            sent.append((time.perf_counter(), seg, rgb))
            if iv:
                await asyncio.sleep(iv / 1000)
        t1 = time.perf_counter()
        for _ in range(int(max(2.0, N / 40) * 10)):
            await asyncio.sleep(0.1)
            if disc["t"]:
                break
        ack33 = [(t, d) for t, d in acks if d[0] == 0x33 and d[1] == 0x05]
        lats = sorted((ack33[k][0] - sent[k][0]) * 1000 for k in range(min(len(ack33), len(sent))))
        med = lats[len(lats) // 2] if lats else float("nan")
        mx = lats[-1] if lats else float("nan")
        last_ack = (ack33[-1][0] - t0) if ack33 else float("nan")
        absorbed = len(ack33) / last_ack if ack33 else float("nan")
        dur = max(t1 - t0, 1e-6)
        line = (f"{iv:6.0f}ms {len(sent):8d} {dur:6.2f}s {len(sent)/dur:7.1f}/s {len(ack33):6d} "
                f"{med:6.1f}ms {mx:6.1f}ms  dernier ack à {last_ack:5.2f}s = {absorbed:5.1f} pkt/s absorbés")
        if disc["t"]:
            line += f"  ⚠️ DÉCONNEXION à t={disc['t']-t0:.2f}s après {len(sent)} envois / {len(ack33)} acks"
        if err:
            line += "  " + err
        if not disc["t"]:
            try:
                await c.write_gatt_char(WRITE_UUID, pkt(0xAA, 0xA3, ZERO), response=False)
                for g in range(1, 6):
                    await c.write_gatt_char(WRITE_UUID, pkt(0xAA, 0xA5, bytes([g])), response=False)
                    await asyncio.sleep(0.15)
                await asyncio.sleep(0.8)
                expected = {}
                for _, seg, rgb in sent:
                    expected[seg] = rgb
                actual = {}
                for g, trip in segs_read.items():
                    for k, (lum, r, gg, b) in enumerate(trip):
                        actual[(g - 1) * 3 + k + 1] = (r, gg, b)
                ok = sum(1 for sg, rgb in expected.items() if actual.get(sg) == rgb)
                miss = [sg for sg in expected if actual.get(sg) != expected[sg]]
                line += f"  {ok}/{len(expected)} segments OK" + (f" manqués: {miss}" if miss else "")
            except Exception as e:
                line += f"  relecture impossible ({e})"
        print(line, flush=True)
        return bool(disc["t"])


async def main():
    print(f"{'interv.':>8} {'envoyés':>8} {'durée':>7} {'débit':>9} {'acks':>6} {'lat.med':>8} {'lat.max':>8}")
    for iv in INTERVALS:
        for attempt in range(3):
            try:
                await palier(iv)
                break
            except Exception as e:
                print(f"{iv:6.0f}ms  !! {e} (tentative {attempt+1})", flush=True)
                await asyncio.sleep(3)
        await asyncio.sleep(3)


asyncio.run(main())
