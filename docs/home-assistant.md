# Intégration Home Assistant et choix du firmware

Les deux bandes de 15 m (45 IC chacune, voir le README) sont pilotées par un ESP32 sous **ESPHome**, qui
se déclare dans Home Assistant (HA) par l'**API native** ESPHome. Ce document explique le choix du
firmware, ce que HA voit, et les pièges de câblage rencontrés par l'auteur.

## WLED ou ESPHome : la question des timings

WLED envoie par défaut des timings « WS2812x » (0 = 400/850 ns, 1 = 800/450 ns). Le boîtier Govee envoie
312/938 ns et 688/562 ns. L'auteur n'a pas pu conclure sur l'acceptation des timings WS2812x par ces IC :
son seul essai a eu lieu à travers un level shifter douteux (non concluant). Le firmware
[`firmware/wifi-test`](../firmware/wifi-test/) a une route `/timing?t=ws2812x` pour refaire l'essai à chaud :

| Résultat avec `ws2812x` | Route |
|---|---|
| Couleurs justes et stables sur les 45 IC, chenillard propre | WLED tel quel devrait convenir (❓ jamais constaté par l'auteur) |
| Flashs, couleurs fausses, IC éteints | ESPHome avec timings sur mesure (la route retenue) |

**Route retenue : ESPHome.** Le composant `esp32_rmt_led_strip` accepte les quatre durées
(`bit0_high`, `bit0_low`, `bit1_high`, `bit1_low`) : on y met directement les valeurs mesurées.
Voir [`../esphome/govee-bandeaux.yaml`](../esphome/govee-bandeaux.yaml) et [`../esphome/README.md`](../esphome/README.md).

## Ce que HA voit

Après ajout de l'appareil (*Paramètres → Appareils et services → ESPHome*, clé de chiffrement = `api_key`
de `secrets.yaml`) :

| Entité | Rôle |
|---|---|
| `light.bandeaux_led_bande_haut` | bande 1, GPIO16, 45 IC (couleur, luminosité, effets) |
| `light.bandeaux_led_bande_bas` | bande 2, GPIO17, 45 IC |
| `light.bandeaux_led_ambilight` | lumière virtuelle de 90 pixels (haut puis bas), pour les flux E1.31 / UDP WLED |
| `sensor.…_wifi`, `sensor.…_uptime`, `text_sensor` IP, `button` redémarrer | diagnostic |

(Les identifiants exacts dépendent du nom d'appareil et de la langue.)

Deux actions ESPHome sont exposées à HA :

- `esphome.govee_bandeaux_set_segments` : `data: { rgb: [r,g,b, … 15 triplets] }`. Reproduit les 15
  « segments » du boîtier d'origine (3 IC par segment sur 45) sur les deux bandes ; sert à recréer des
  scènes à 15 couleurs.
- `esphome.govee_bandeaux_paint` : `data: { strip: "haut"|"bas", spec: "1-12:FF8000,13-45:5000FF" }`
  (pixels 1 à 45, plage ou pixel seul, couleur `RRGGBB`, le reste reste noir). L'effet « Repères »
  (pixel 1 rouge, multiples de 5 bleus, de 10 verts, dernier blanc) aide à situer les pixels le long
  d'un meuble ou d'un mur. Script d'appel depuis un PC : [`../tools/paint.py`](../tools/paint.py).

Pas de limiteur de courant dans ESPHome pour les bandes adressables. Voir « Puissance » dans le README.

## Câblage définitif de l'auteur : alimentation et level shifter

Montage final : alim 24 V → bandeaux (boîtier Govee retiré) ; module buck 7-100 V → 5 V sur l'entrée 5 V
de l'ESP ; GND de l'ESP relié directement au GND du bandeau ; **ESP32-S3** : GPIO16 → 74AHCT125 broches
2 → 3 → 330 Ω → DATA haut ; GPIO17 → broches 5 → 6 → 330 Ω → DATA bas.

| Broche 74AHCT125 | Branchement |
|---|---|
| 14 VCC, 10 3OE, 13 4OE | 5 V |
| 7 GND, **1 1OE, 4 2OE**, 9 3A, 12 4A | GND (⚠️ OE actif bas : **jamais en l'air**) |
| 2 → 3 / 5 → 6 | GPIO16 → DATA haut / GPIO17 → DATA bas |
| 8, 11 | rien |

Ce qui a été constaté (pour ne pas recommencer) :

1. **Avec le boîtier Govee retiré et une alim par buck, les couleurs étaient fausses.** Tension (5,11 V au
   `5V`, 3,30 V au `3V3`), masse (directe), courant et condensateurs de sortie ont été écartés un à un.
   Sur alimentation USB le résultat redevenait correct : le bruit du buck faisait basculer un signal
   **déjà hors spécification** (WS2811 : VIH min = 0,7 × VDD = 3,5 V ; l'ESP sort 3,3 V).
2. **Remède : un 74AHCT125** (entrées TTL, sortie 5 V). Le 3,3 V direct avait fonctionné pendant les essais,
   avec le 3,3 V très propre du boîtier : c'était hors spécification et ça ne tient pas dans la durée.
3. **Entrées OE laissées en l'air** au premier câblage : un canal marchait « par chance », l'autre à peine.
4. **ESP32-S3, 2ᵉ bande muette** (`RMT TX timeout`, composant marqué FAILED) : le S3 n'a que 192 symboles
   RMT d'émission pour tous les canaux ; le défaut d'ESPHome en prend 192 par bande. Remède :
   `rmt_symbols: 96` sur chaque bande (déjà dans le YAML).
5. Remplacement d'un ESP32 par un autre dans HA : HA refuse un appareil dont l'adresse MAC change
   (« Unexpected device found ») et propose une réparation par migration, qui conserve les entités.

## Plan B resté théorique : garder le boîtier

Le SoC Bluetooth du boîtier accepte sur son UART les mêmes paquets de 20 octets que le protocole BLE
Govee déjà documenté par d'autres. Un ESP à la place du module WiFi pourrait donc piloter le boîtier en
local. Non réalisé : le projet remplace le boîtier, il ne le pilote pas. Pour piloter le boîtier d'origine
par Bluetooth, voir le projet séparé `govee-ble-mqtt` du même auteur.
