# ESPHome : firmware des bandeaux

`govee-bandeaux.yaml` est le firmware qui remplace le boîtier Govee : deux bus de 45 IC (GPIO16 et GPIO17),
timings relevés sur le boîtier, ordre BRG, effets, flux E1.31 et UDP WLED, lumière virtuelle « Ambilight »
de 90 pixels, actions pour Home Assistant. Il n'utilise que des composants **intégrés à ESPHome** (aucun
composant externe).

Cible de l'auteur : ESP32-S3 N16R8 (`esp32-s3-devkitc-1`). Pour un ESP32 classique, changer `board`
(et `rmt_symbols` n'est alors plus nécessaire : ❓ non essayé).

## Installation

```
cd esphome
python -m venv .venv
.venv\Scripts\pip install esphome           # Linux : .venv/bin/pip install esphome
cp secrets.yaml.example secrets.yaml        # puis remplir wifi_ssid, wifi_password, api_key, ota_password
```

Dans `govee-bandeaux.yaml`, adapter le bloc `wifi.manual_ip` (les adresses `192.0.2.x` sont des exemples) ou
le retirer pour le DHCP. `secrets.yaml` est ignoré par git : ne le publiez pas.

## Compiler / flasher

```
esphome config govee-bandeaux.yaml                       # valider
esphome run --device COM5 govee-bandeaux.yaml            # 1re fois : USB (port COM ou /dev/ttyUSB0)
esphome run govee-bandeaux.yaml                          # ensuite : OTA
esphome logs govee-bandeaux.yaml
```

⚠️ Sous Windows, lancer ces commandes depuis PowerShell ou cmd, **pas depuis Git Bash** : l'installeur ESP-IDF
d'ESPHome refuse MSYS/MinGW (« MSys/Mingw is not supported »).

## Brancher à Home Assistant

*Paramètres → Appareils et services → Ajouter → ESPHome*, hôte = l'adresse de l'ESP, port 6053, clé de
chiffrement = `api_key` de `secrets.yaml`. Entités et actions : [`../docs/home-assistant.md`](../docs/home-assistant.md).

## Tester sans Home Assistant

Page web de l'ESP (`http://<adresse>/`) pour allumer, choisir couleur et effet. Les URL REST
`/light/<id>/turn_on` ont répondu 404 avec ESPHome 2026.8 : passer par l'API native avec le script fourni
(dépendance : `aioesphomeapi`, présente dans le venv d'ESPHome) :

```
.venv\Scripts\python ..\tools\esphome_api_test.py                     # démo
.venv\Scripts\python ..\tools\esphome_api_test.py 192.0.2.230 rgb FF8000
.venv\Scripts\python ..\tools\esphome_api_test.py 192.0.2.230 effect "Flux WLED UDP"
.venv\Scripts\python ..\tools\esphome_api_test.py 192.0.2.230 off
```

## Gros flux (ambilight, musique) : pas par Home Assistant

L'API de HA encaisse une dizaine de commandes par seconde. Pour la vidéo ou le son, envoyer des pixels à
30-60 img/s avec un des deux protocoles que le firmware écoute ; il suffit que l'effet correspondant soit actif.

| Flux | Réglage côté émetteur | Effet à activer |
|---|---|---|
| E1.31 / sACN | multicast, univers 1 (haut) et 2 (bas), 135 canaux chacun ; ou univers 1 sur la lumière « Ambilight » (270 canaux) | « Flux E1.31 » |
| UDP WLED (DRGB / DNRGB / WARLS) | UDP, port 21324 | « Flux WLED UDP » |

Hyperion : périphérique « WLED » ou « E1.31 », ordre RGB (le BRG est géré côté ESP). Test depuis un PC :
`python ../tools/wled_udp_test.py <adresse>` (arc-en-ciel défilant à 30 img/s).

## Puissance

Alim Govee 24 V / 2 A pour 90 IC. Le boîtier d'origine ne dépasse jamais 26 % de la puissance en couleur :
rester à 50 % de luminosité ou moins en blanc plein, monter en surveillant l'alimentation. ESPHome n'a pas de
limiteur de courant pour les bandes adressables.
