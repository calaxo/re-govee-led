"""Client OTA ArduinoOTA minimal (remplace espota.py quand celui-ci ne recoit pas la reponse UDP).

Usage : python tools/ota_push.py <ip_esp> <firmware.bin> [ip_pc] [port=40170]
Protocole : invitation UDP "0 <port> <taille> <md5>" sur 3232 -> l'ESP repond "OK" puis se connecte
en TCP sur ip_pc:port ; on lui envoie le binaire par blocs de 1460 octets, il acquitte chaque bloc,
et repond "OK" a la fin avant de redemarrer.
"""
import hashlib, socket, sys, time

esp_ip = sys.argv[1]
fw_path = sys.argv[2]
host_ip = sys.argv[3] if len(sys.argv) > 3 else None
port = int(sys.argv[4]) if len(sys.argv) > 4 else 40170
fw = open(fw_path, "rb").read()
md5 = hashlib.md5(fw).hexdigest()

if host_ip is None:   # IP locale utilisee pour joindre l'ESP
    tmp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); tmp.connect((esp_ip, 3232)); host_ip = tmp.getsockname()[0]; tmp.close()

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind((host_ip, port)); srv.listen(1); srv.settimeout(15)

udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); udp.settimeout(6); udp.bind(("0.0.0.0", port))
msg = f"0 {port} {len(fw)} {md5}\n".encode()
print(f"invitation -> {esp_ip}:3232 (retour TCP {host_ip}:{port}, {len(fw)} octets)")
udp.sendto(msg, (esp_ip, 3232))
try:
    data, addr = udp.recvfrom(64)
except socket.timeout:
    print("pas de reponse UDP de l'ESP"); sys.exit(1)
print("reponse UDP :", data)
if not data.startswith(b"OK"):
    print("reponse inattendue (auth ?)"); sys.exit(1)

print("attente de la connexion TCP de l'ESP…")
conn, caddr = srv.accept(); conn.settimeout(10)
print("connecte depuis", caddr)
sent = 0; t0 = time.time()
while sent < len(fw):
    chunk = fw[sent:sent + 1460]
    conn.sendall(chunk); sent += len(chunk)
    try:
        ack = conn.recv(32)
    except socket.timeout:
        print("\npas d'acquittement, abandon"); sys.exit(1)
    if not ack:
        print("\nconnexion fermee par l'ESP"); sys.exit(1)
    if b"OK" in ack and sent >= len(fw): break
    print(f"\r{sent*100//len(fw):3d} %", end="", flush=True)
print(f"\nenvoye en {time.time()-t0:.1f} s, attente du OK final…")
conn.settimeout(15)
try:
    while True:
        r = conn.recv(32)
        if not r: break
        if b"OK" in r: print("OK : l'ESP redemarre"); break
        if b"ERROR" in r: print("erreur ESP :", r); sys.exit(1)
except socket.timeout:
    print("pas de OK final (souvent sans consequence : verifier /status dans 10 s)")
conn.close(); srv.close(); udp.close()
