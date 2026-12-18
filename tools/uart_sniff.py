"""Écoute l'UART de log du module WiFi Govee (FTDI sur TX2/GND) et enregistre.

Usage :
    python tools/uart_sniff.py [COM3] [durée_s=40] [baud=115200] [fichier_sortie]

- Affiche en direct ce qui arrive, écrit le brut (.bin) et le texte (.txt).
- Ne branche PAS le VCC du FTDI : GND + RX (sur TX2 du module) suffisent.
- ⚠️ Le log contient le SSID, les topics MQTT, la MAC : ne pas commiter le fichier brut.
"""
import sys, time, serial

port = sys.argv[1] if len(sys.argv) > 1 else "COM3"
dur = float(sys.argv[2]) if len(sys.argv) > 2 else 40.0
baud = int(sys.argv[3]) if len(sys.argv) > 3 else 115200
out = sys.argv[4] if len(sys.argv) > 4 else time.strftime("uart-%Y%m%d-%H%M%S")

s = serial.Serial(port, baud, timeout=0.2)
s.reset_input_buffer()
buf = bytearray()
t0 = time.time()
print(f"[{port} @ {baud}] écoute {dur:.0f} s… (Ctrl+C pour arrêter)")
try:
    while time.time() - t0 < dur:
        d = s.read(4096)
        if d:
            buf += d
            sys.stdout.write(d.decode("ascii", "replace"))
            sys.stdout.flush()
except KeyboardInterrupt:
    pass
finally:
    s.close()

open(out + ".bin", "wb").write(buf)
open(out + ".txt", "w", encoding="utf-8").write(buf.decode("ascii", "replace"))
print(f"\n\n{len(buf)} octets → {out}.bin / {out}.txt")
