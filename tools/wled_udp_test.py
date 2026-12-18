"""Émetteur de test « gros flux » : envoie des trames DRGB (protocole UDP WLED) à N img/s.

Usage : python tools/wled_udp_test.py <ip> [n_leds=45] [fps=30] [duree_s=20] [port=21324]
Motif : arc-en-ciel qui défile. L'effet « Flux WLED UDP » doit être actif sur la lumière ESPHome
(page web, HA, ou : curl -X POST "http://IP/light/bande_led/turn_on?effect=Flux%20WLED%20UDP").
Format DRGB : octet 0 = 2 (DRGB), octet 1 = timeout en s (255 = infini… ici 2 s), puis R,G,B × n.
"""
import colorsys, socket, sys, time

ip = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 45
fps = float(sys.argv[3]) if len(sys.argv) > 3 else 30
dur = float(sys.argv[4]) if len(sys.argv) > 4 else 20
port = int(sys.argv[5]) if len(sys.argv) > 5 else 21324

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
t0 = time.time(); frames = 0
print(f"DRGB → {ip}:{port}, {n} LED, {fps:.0f} img/s pendant {dur:.0f} s")
while time.time() - t0 < dur:
    phase = (time.time() - t0) * 0.25
    pkt = bytearray([2, 2])
    for i in range(n):
        r, g, b = colorsys.hsv_to_rgb((i / n + phase) % 1.0, 1.0, 0.4)   # 40 % de puissance
        pkt += bytes([int(r * 255), int(g * 255), int(b * 255)])
    s.sendto(pkt, (ip, port)); frames += 1
    time.sleep(max(0, (t0 + frames / fps) - time.time()))
print(f"{frames} trames envoyées ({frames / (time.time() - t0):.1f} img/s)")
