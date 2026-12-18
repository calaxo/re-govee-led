"""Pilote un boîtier Govee (H618A/H618F…) en Bluetooth LE depuis le PC, avec le protocole BLE Govee.

Usage :
    python tools/ble_govee.py <adresse BLE> [scenario]
    scenario = "demo" (défaut : ON, rouge, lum 50 %, 3 segments, lum 100 %)
             | "off" | "on" | "color RRGGBB" | "bright N" | "seg N RRGGBB"

Paquets 20 octets : [0x33 | 0xAA] cmd data… + XOR de tous les octets en dernier.
Service 00010203-0405-0607-0809-0a0b0c0d1910, écriture …2b11, notifications …2b10.
⚠️ Ne pas viser le boîtier installé au mur : passer explicitement l'adresse du boîtier de banc.
"""
import asyncio, sys, time
from bleak import BleakClient

WRITE_UUID = "00010203-0405-0607-0809-0a0b0c0d2b11"
NOTIFY_UUID = "00010203-0405-0607-0809-0a0b0c0d2b10"

def pkt(head: int, cmd: int, data: bytes = b"") -> bytes:
    p = bytearray([head, cmd]) + bytearray(data)
    p += b"\x00" * (19 - len(p))
    x = 0
    for b in p: x ^= b
    return bytes(p + bytes([x]))

def seg_mask(*segs: int) -> bytes:
    """segments numérotés 1..15 → 2 octets little-endian (bit0 = segment 1)."""
    m = 0
    for s in segs: m |= 1 << (s - 1)
    return bytes([m & 0xFF, (m >> 8) & 0xFF])

CMD = {
    "keepalive": lambda: pkt(0xAA, 0x01),
    "on":        lambda: pkt(0x33, 0x01, b"\x01"),
    "off":       lambda: pkt(0x33, 0x01, b"\x00"),
    "bright":    lambda n: pkt(0x33, 0x04, bytes([n])),                 # n = 0..100 (H618x en %)
    "color":     lambda r, g, b: pkt(0x33, 0x05, bytes([0x15, 0x01, r, g, b, 0, 0, 0, 0, 0]) + seg_mask(*range(1, 16))),
    "seg":       lambda seg, r, g, b: pkt(0x33, 0x05, bytes([0x15, 0x01, r, g, b, 0, 0, 0, 0, 0]) + seg_mask(seg)),
    "get_mode":  lambda: pkt(0xAA, 0x05),
    "get_power": lambda: pkt(0xAA, 0x01),
    "get_bright":lambda: pkt(0xAA, 0x04),
}

def hexs(b: bytes) -> str: return b.hex(" ")

async def run(addr: str, scenario: list[str]):
    notes = []
    def on_notify(_, data: bytearray):
        notes.append(bytes(data)); print(f"    <- notify {hexs(bytes(data))}")
    print(f"connexion à {addr} …")
    async with BleakClient(addr, timeout=20.0) as c:
        print("connecté. services :")
        for s in c.services:
            print("  ", s.uuid)
            for ch in s.characteristics:
                print("     ", ch.uuid, ch.properties)
        await c.start_notify(NOTIFY_UUID, on_notify)
        async def send(name, *args, wait=1.5):
            p = CMD[name](*args)
            print(f"-> {name}{args}: {hexs(p)}")
            await c.write_gatt_char(WRITE_UUID, p, response=False)
            await asyncio.sleep(wait)
        await send("keepalive", wait=0.5)
        for step in scenario:
            parts = step.split()
            k = parts[0]
            if k == "on" or k == "off": await send(k)
            elif k == "bright": await send("bright", int(parts[1]))
            elif k == "color":
                v = int(parts[1], 16); await send("color", v >> 16 & 255, v >> 8 & 255, v & 255)
            elif k == "seg":
                v = int(parts[2], 16); await send("seg", int(parts[1]), v >> 16 & 255, v >> 8 & 255, v & 255)
            elif k == "get": await send("get_mode"); await send("get_power"); await send("get_bright")
            elif k == "sleep": await asyncio.sleep(float(parts[1]))
        await c.stop_notify(NOTIFY_UUID)
    print(f"\n{len(notes)} notifications reçues")

if __name__ == "__main__":
    addr = sys.argv[1]
    sc = sys.argv[2:] or ["on", "color FF0000", "bright 50", "seg 1 FF0000", "seg 2 00FF00", "seg 3 0000FF", "seg 15 FFFFFF", "bright 100", "get"]
    asyncio.run(run(addr, sc))
