# 🔩 Le boîtier Govee vu de l'intérieur — architecture, module WiFi « H100x », où reprendre le 3,3 V

Synthèse de recherches web (documents publics) sur ce qu'il y a **dans** un boîtier de commande Govee de
bandeau RGBIC, pour :

1. comprendre **qui pilote quoi** (ce n'est pas la puce WiFi qui commande les LED) ;
2. identifier le module marqué **`H1003V1.0`** sur le boîtier de banc de l'auteur ;
3. savoir **où reprendre le 3,3 V** quand la pastille « debug 3V3 » du boîtier de banc est arrachée.

> État du boîtier de banc de l'auteur : ancien contrôleur Govee, pastille 3V3 de l'en-tête debug arrachée,
> **fonctionne toujours** dans l'app (donc alim et logique intactes). Chute de bandeau : ~20 LED
> allumées, plusieurs LED éclatées.

---

## 1. Architecture commune à tous les boîtiers Govee ouverts sur le web

Trois teardowns indépendants (H6141 sur elektroda, H619A chez spezifisch, lampe RGBICWW chez
lemonlime) montrent **la même architecture** :

```
 Alim 12/24 V ──► buck/LDO ──► 3,3 V ──┬──► SoC BLE  (Telink TLSR8269 / Beken BK3269 / FreqChip FR8016HA)
                                       │      ├── 3 boutons, micro, IR
                                       │      ├── DATA ► bandeau (WS281x, niveau 5 V)
                                       │      └── UART 3,3 V  ◄──►  module WiFi
                                       └──► module WiFi (Realtek RTL8710BN / RTL8720CF) = pont cloud ↔ UART
```

| Élément | Rôle | Conséquence pour le projet |
|---|---|---|
| **SoC Bluetooth** (Telink/Beken/FreqChip) | ⭐ **le vrai cerveau** : boutons, micro, effets, **génère la trame WS281x** vers le bandeau | C'est **sa** sortie DATA qu'on sonde pour le décodage ([decodage-signal.md](decodage-signal.md)) |
| **Module WiFi** (Realtek) | simple **passerelle** cloud/LAN → commandes UART vers le SoC BLE | Sans WiFi, le boîtier marche toujours en BLE + boutons |
| **UART BLE ↔ WiFi** (3,3 V) | protocole propriétaire Govee (pas TuyaMCU) | ⭐ Piste bonus : **sniffer cet UART** donne le protocole de commande du SoC BLE |
| **En-têtes debug** au silkscreen | `WIFI_3V3 TX RX GND` · `BT_3V3 RX TX GND` · `GND SWS` (Telink SWire) ou `DP DAT CK MCU_3V3` | Ce sont ces pastilles-là qu'on a (en partie) arrachées |

Sources : fil elektroda « Flashing RTL8710BN T103_V1.0 » (Govee H6141/H61541A1, déc. 2024),
spezifisch « Govee RGB Strip (H619A) Part 1 » (mars 2023), repo GitHub `Govee-RGBICWW-Teardown`
(juin 2024). Liens en fin de doc.

⚠️ **Le message des trois teardowns** : le firmware WiFi est **maison Govee**, pas Tuya. Les outils
d'extraction de pinout (OpenBeken/ltchiptool « extract GPIO ») ne trouvent rien, et reflasher le
module WiFi **ne donne pas la main sur les LED** (c'est le SoC BLE qui les tient). ⇒ Confirme la
stratégie du [README](../README.md) : **remplacer le boîtier**, pas le hacker.

---

## 2. Le module marqué `H1003V1.0` : un module WiFi **maison Govee**, famille « H100x »

Ce n'est **pas** une référence de puce : c'est le **numéro interne Govee d'un module**.

| Boîtier | Marquage du module WiFi | Puce dedans | Source |
|---|---|---|---|
| H619A (2021) | **`H1001-3 V1.0`** `2021/06/21` (silkscreen module) + puce **`W701 L3198H1`** | Realtek **RTL8720CF** (WiFi + BLE 5, Ameba Z2) — confirmé par le rapport FCC 2AQA6-H619E | spezifisch |
| H6141 (2019) | `T103_V1.0` `2019-7-16` + puce **`W302`** | Realtek **RTL8710BN/BX** (Ameba Z) | elektroda |
| Lampe RGBICWW (2024) | module Ai-Thinker **BW12** | Realtek **RTL8710BX** | lemonlime |
| **Boîtier de banc de l'auteur** | **`H1003V1.0`** | ⭐ **très probablement RTL8720CF (W701) ou RTL8710BN (W302)** — à confirmer en lisant la puce sous la loupe | — |

Repères visuels pour trancher (voir la photo du teardown spezifisch, lien en bas de page) :

- **QFN carré ~5×5 mm marqué `W701`** ⇒ RTL8720CF (le « crabe » Realtek n'est pas toujours visible).
- **QFN marqué `W302` + une mémoire flash 8 broches SOIC à côté** (marquée `ZB25VQ16` / `25VQ16` / `25Q16`) ⇒ RTL8710BN.
- Un **quartz 40 MHz** (`40.000`) est présent dans les deux cas.
- Antenne PCB en méandre imprimée **sur le module** (côté « WIFI » du silkscreen de la carte mère).

👉 Dans les deux cas c'est du **Realtek Ameba**, alimenté en **3,3 V**, avec **UART2 = `TX2`/`RX2`
= LOG UART** pour le boot log et le flash (`ltchiptool`), et une broche **`CEN`** (chip enable /
reset). Ces trois broches + `3V3` + `GND` sortent **sur les pastilles du bord du module**.

---

## 3. ⭐ Où reprendre le 3,3 V (la pastille debug est arrachée)

Le 3,3 V n'existe pas qu'à un endroit : **tout le plan 3,3 V est le même nœud**. Par ordre de
confort, du plus simple au plus délicat :

| # | Point de reprise | Comment le trouver | Confort de soudure |
|---|---|---|---|
| 1 | ⭐ **L'autre en-tête 3V3** : `BT_3V3` (ou `MCU_3V3`) si c'est `WIFI_3V3` qui est parti — et inversement | Silkscreen à côté du 2ᵉ en-tête de pastilles (côté BLE). Sur le H6141 et le H619A, `WIFI_3V3` et `BT_3V3` sont **le même 3,3 V** (à vérifier au multimètre : continuité < 1 Ω entre les deux, boîtier **hors tension**) | 🟢 trou métallisé ou pastille ronde, fil fin, trivial |
| 2 | ⭐ **Sortie du régulateur 3,3 V** (LDO SOT-23-5 / SOT-89, ou buck) | Boîtier alimenté, multimètre : chercher la broche à **3,30 V** sur le petit régulateur près de l'entrée d'alim. Souvent marqué `662K` (XC6206 3,3 V) ou un SOT-23-5 à côté d'une self `3R3`/`4R7` | 🟢 broche large, ou mieux : **la grosse capa céramique** juste derrière (pastille + de la capa = 3,3 V) |
| 3 | **Une capa de découplage du module WiFi** (100 nF / 10 µF) côté `3V3` | Les petites capas collées aux pastilles d'alim du module ; le côté à 3,3 V se lit au multimètre | 🟡 CMS 0603, chauffer peu, fil ⌀ 0,15 mm |
| 4 | **La pastille `3V3` du bord du module lui-même** | Sur les modules Realtek, `3V3` est une pastille du bord (voir §4 pour l'ordre) ; elle est déjà soudée à la carte, on se pose **dessus** | 🟡 pastille ~1×1,5 mm, faisable au fer fin |
| 5 | **Réparer la pastille arrachée** | Gratter le vernis vert sur **la piste** qui partait de la pastille (elle mène au plan 3,3 V), étamer, coller un fil | 🟠 si la piste est encore là ; sinon oublier |

⚠️ **Règles** :
- **Vérifier au multimètre AVANT de souder** : `3,3 V` par rapport au `GND` de l'en-tête, boîtier
  alimenté par **son** alim. Un point à 5 V ou 12/24 V soudé sur `VCC` d'un adaptateur USB-UART le
  tue.
- Ne pas confondre avec `BT_3V3` **si** un jour Govee le sépare (rare, mais c'est un multimètre à
  20 c€ pour le savoir).
- **Pour sniffer l'UART on n'a même pas besoin du 3,3 V** : `GND` + `TX` (+ `RX`) suffisent sur un
  analyseur logique ou un USB-UART **sans brancher son VCC**. Le 3,3 V ne sert que si on veut
  **alimenter le module seul** ou le passer en mode download.

---

## 4. Brochage des modules Realtek Ameba (pour se repérer sur `H1003`)

Deux puces possibles, deux familles LibreTiny. La broche à retenir dans les deux cas : **`TX2`/`RX2` =
LOG UART = flash**, **`CEN` = reset**.

### Si c'est un **RTL8710BN/BX** (module type T103 / BW12 / W302)

| Broche | Fonction | Note |
|---|---|---|
| `3V3`, `GND` | alim 3,3 V | |
| `CEN` | chip enable (reset actif bas) | à mettre à GND pour reset |
| `PA30` = **TX2** | LOG UART TX | → RX de l'adaptateur |
| `PA29` = **RX2** | LOG UART RX, **strapping pin** | → TX de l'adaptateur |
| `PA23` = TX0, `PA18` = RX0 | UART0 « données » | ⭐ **c'est celui câblé vers le SoC BLE** (elektroda : « TX/RX not log ones are wired to something ») |
| `PA14`/`PA15` | SWCLK / SWDIO | debug SWD |

Mode download (LibreTiny) : `PA30` à GND → reset (`CEN` à GND puis relâcher, ou power-cycle) →
relâcher `PA30` → `ltchiptool`. Sur le boîtier H6141, les pastilles de la carte mère n'étaient bonnes
**que pour VCC/GND** ; il a fallu prendre `TX2`/`RX2`/`CEN` **directement sur le bord du module**.

### Si c'est un **RTL8720CF** (module type W701 / WBR / BW15)

| Broche | Fonction | Note |
|---|---|---|
| `3V3`, `GND` | alim 3,3 V | alim **stable** obligatoire : la plupart des échecs de flash = chute de tension |
| `CEN` | chip enable | |
| `PA16` = **TX2** (Log_TX) | LOG UART TX | → RX adaptateur |
| `PA15` = **RX2** (Log_RX) | LOG UART RX | → TX adaptateur |
| `PA00` | **strapping** : à **3,3 V** (⚠️ pas GND) pour le mode download | inverse de l'ESP |
| `PA13` = RX0 | ne **pas** le laisser à GND au boot | |

Outil : `ltchiptool` (famille `realtek-ambz2`). OpenBeken supporte le RTL8720CF ; ESPHome/LibreTiny
supporte les deux.

⚠️ **Utilité réelle pour ce projet** : **quasi nulle**. Reflasher le module WiFi ne pilote pas les LED
(cf. §1). Le seul intérêt d'un accès UART ici est de **lire le boot log** et de **sniffer le dialogue
BLE ↔ WiFi** pour apprendre le protocole du SoC BLE — utile si un jour on veut garder le boîtier et
juste remplacer le module WiFi par un ESP « pont MQTT » (plan B), mais le plan A reste WLED.

---

## 5. Ce que ça change dans le plan d'attaque

| Étape du README | Impact |
|---|---|
| 1 — capturer la trame | **Inchangé**. La DATA sort du **SoC BLE**, niveau **5 V** attendu (spezifisch : « 5 V logic level, 24 V supply », WS2812-like, **trame toutes les 20 ms**, 20 segments × 6 LED sur un H619A 5 m) |
| 2 — identifier l'IC du bandeau | Piste : Govee = **WS2811** 12 V ou **WS2812-compatible** 24 V selon la génération ; **6 LED par segment/IC** sur le H619A |
| 3 — ESP32 + WLED | **Inchangé** ; le level shifter reste requis (la trame Govee est bien à 5 V) |
| Plan B (garder le boîtier) | Possible en théorie : remplacer le module WiFi par un ESP qui parle l'UART Govee au SoC BLE. Mais protocole propriétaire à rétro-ingénier ⇒ **plus long que WLED**. Ne pas s'y perdre |

Le boîtier « H1003 » reste un **générateur de référence parfait** : il faut juste **GND + sonde sur
DATA**, pas de 3,3 V.

---

## 6. À vérifier avant de souder (multimètre + loupe)

- Lire le marquage du **QFN** du module : `W701` (→ RTL8720CF) ou `W302` (→ RTL8710BN) ? Y a-t-il une **flash 8 broches** à côté ?
- Lire le silkscreen des **en-têtes** de la carte mère (`WIFI_3V3 TX RX GND` / `BT_3V3 RX TX GND` / `SWS`…).
- Hors tension : **continuité** entre les points 3,3 V.
- Sous tension (alim Govee) : mesurer **3,30 V** au point choisi (§3) avant de souder quoi que ce soit.
- Noter le marquage de la **carte mère** (format `H6xxxV1.0` + date) : il identifie la génération du boîtier.
- Les photos internes de l'homologation FCC du H618F (identifiant `2AQA6-H618F`, sur fccid.io) diraient quel module est dans le boîtier : ❓ non consultées.

---

## 7. ✅ Capture UART — ce que le boîtier a avoué (FTDI, 115200 8N1)

Le FTDI branché sur l'en-tête debug du module WiFi reçoit **le log de boot et d'exécution** du module.
Le journal brut n'est **pas publié** (il contient le nom du réseau Wi-Fi, une adresse MAC et des identifiants de compte et d'appareil). Outil : [`../tools/uart_sniff.py`](../tools/uart_sniff.py).

| Ce que dit le log | Valeur | Conséquence |
|---|---|---|
| Plateforme | `== Rtl8710c IoT Platform ==`, `rtl8720cf_ble_app_init`, `Device_Name: rtl8720cf` | ⭐ Module **`H1003V1.0` = Realtek RTL8720CF** (Ameba Z2, WiFi + BLE 5). Brochage §4, 2ᵉ tableau |
| SKU du boîtier | **`sku:H618A`** | ⭐ L'« ancien » boîtier est un **H618A**, même famille que les H618F installés ⇒ bandeau et IC **très probablement identiques** : le banc est représentatif |
| Firmwares | WiFi hw `1.02.00` / sw `2.06.02` (build 30 oct. 2024) · BLE hw `2.01.02` / sw `2.06.15` | À jour (OTA 2024) |
| Bootloader | ROM v3.0, boot loader Sep 15 2020 | |
| Cloud | MQTT/TLS 8883 vers AWS IoT `…iot.us-east-1.amazonaws.com`, topics de la forme `GD/<identifiant>` (appareil) et `GA/<identifiant>` (compte) | Tout passe par le cloud US |
| LAN API | UDP multicast `239.255.255.250:4001` (découverte), écoute `:4003` ; **`"lanSwitch":0`** | ⭐ Le **LAN Control est désactivé** côté serveur pour ce boîtier ⇒ explique pourquoi `govee2mqtt` ne le voit pas en local. Ça s'active dans l'app (*Paramètres → LAN Control*), mais ça ne donne que ON/OFF/couleur unie (cf. README Vérité n°1) |
| UART BLE ↔ WiFi | Trames `55 01 …` visibles en clair dans le log (`uart recv:`) | Protocole ci-dessous |

### Le protocole UART entre le SoC BLE et le module WiFi (déduit du log)

```
55 01 LL LL 00 00 CC <payload LL octets> KK
│  │  └─┴─ longueur payload, little-endian
│  └─ toujours 0x01
└─ en-tête 0x55                          CC = type de commande, KK = somme de TOUS les octets précédents mod 256
```

Vérifié sur 3 trames : `55 01 00 00 00 00 CA` → Σ = 0x120 → `20` ✓ ; `55 01 06 00 00 00 C3 01 00 FF 00 00 00` → Σ = 0x21F → `1F` ✓.

| `CC` | Sens | Payload observé | Signification |
|---|---|---|---|
| `0xC0` | BLE → WiFi | 60 octets : UUID ASCII, `H618A`, versions `2.06.15`, `2.01.02` | Identification du SoC BLE au boot |
| `0xCA` | BLE → WiFi | vide | demande d'heure (« can't get time » tant que pas de NTP) |
| `0xC7` | BLE → WiFi | `02 00` | offset horaire / sync |
| `0xC1` | BLE → WiFi | 93 octets : `0D 00 01 64 00 02 01 0A 8D 20 20 00 00` + **4 paquets de 20 octets** `AA 05…`, `AA 11…`, `AA 12…`, `AA 23…` | **État complet** : on=1, brightness=100 (`0x64`), mode=10 (`0x0A`), RGB = `8D 20 20`. Les 4 paquets `AA xx` sont exactement les **commandes BLE Govee** (celles que le protocole Bluetooth rétro-ingénié sur GitHub utilise), publiées telles quelles en base64 dans le JSON MQTT `op.command` |
| ⭐ `0xC3` | BLE → WiFi | `01 RR GG BB 00 00` | **Changement de couleur** (rapport d'état). Observé en direct : vert `01 00 FF 00`, rouge `01 FF 00 00`, bleu `01 00 00 FF` |
| `0x63` | WiFi → BLE puis écho | 120 octets = **6 paquets `AA A5 …`** de 20 octets | Commande cloud `ptReal` (segments/scène) transmise au SoC BLE : `AA A5 <n°groupe> 14 8D 20 20 …` — 3 × RGB par paquet |
| `0x03` | BLE → WiFi | `BB 00 01 B2 00 08` | heartbeat/statut périodique |

### Captures 2 à 4 (même soirée) — scènes, musique, segments, ON/OFF vus passer

Décodage avec [`../tools/uart_decode.py`](../tools/uart_decode.py) ; les sorties décodées (sans identifiants) sont dans [`mesures/`](mesures/) (`uart-log-*.decoded.txt`).

⚠️ **Piège n°1 : téléphone en Bluetooth = on ne voit rien.** Quand l'app est connectée en BLE au
boîtier, les commandes vont directement au SoC BLE ; le module WiFi ne voit passer que le rapport de
couleur `0xC3`. **Couper le Bluetooth du téléphone** force l'app à passer par le cloud ⇒ tout transite
par l'UART et le log MQTT.

⚠️ **Piège n°2 : mode musique = log inondé.** Dès que le mode musique est actif, le module WiFi
imprime `free heap:[…]` à ~300 lignes/s (capture 4 : 21 000 lignes en 70 s, plus rien d'autre). Le
spam s'arrête dès qu'on quitte le mode musique. Sortir du mode musique avant de sniffer.

Chaîne observée pour chaque action dans l'app : `CLOUD` (MQTT `Receive Message`, cmd + paquets base64)
→ `UART cmd=0x63` (le module renvoie au SoC BLE **les mêmes paquets 20 octets**, et le SoC répond par
un ack `33 05 00…` / `A3 nn`) → `PUB` (état republié sur `GA/…`).

| Action dans l'app | Commande cloud | Paquets 20 octets (= protocole BLE Govee) | État renvoyé (`0xC1`, `mode:`) |
|---|---|---|---|
| Couleur unie | `colorwc {r,g,b}` | *(pas de paquet : le module envoie une trame propre, le SoC répond `0xC3 00 RR GG BB`)* | `mode:2` ? (couleur), `mode:21` vu avec segments tous identiques |
| ON / OFF | `turn {open:true/false}` | — | `turn:1` / `turn:0` dans `0xC1` |
| **Scène simple** | `ptReal` | `33 05 04 <id>` (ex. scène 1) | `mode:4` |
| **Scène « riche »** (nouvelles scènes) | `ptReal` | `A3 00 …` `A3 01 …` … `A3 FF …` (définition de l'effet, 17 octets utiles par paquet) puis `33 05 04 <id16 LE>` (ex. `76 08` = scène 2166, `77 08` = 2167) | `mode:4` |
| **DIY** | `ptReal` | `A3 00 … A3 FF` (couleurs RGB visibles en clair : `ff 00 00`, `00 ff 00`…, vitesse, type) puis `33 05 0A 20 03` | `mode:10` |
| **Musique** | `ptReal` | ⭐ `33 05 13 <mode musique> <sensibilité 0x63=99>` (vu : modes 4 et 5) | `mode:19`, état `aa 05 13 05 63 …` |
| **Lecture des segments** | `ptReal` avec `AA A3 00…` + 5 × `AA A5 <groupe> 00…` | Réponse `0x63` : `AA A3 01…` + **5 paquets `AA A5 g` × 3 segments** `[lum RR GG BB]` ⇒ **15 segments** sur le H618A, ~1 m chacun sur 15 m | `mode:21` quand tous identiques |
| Écriture d'un segment | *(pas capturé — à refaire, Bluetooth coupé, hors musique)* | attendu : `33 05 15 01 RR GG BB <masque segments>` (protocole BLE RGBIC connu) | |

Octet `lum` des segments : `0x14` = 20 à luminosité 100 % — échelle inconnue (peut-être 0-20 ou un flag). À corréler avec un changement de luminosité (pas capturé non plus).

⭐ **Bilan pour le décodage du bandeau** : le H618A/H618F a **15 segments logiques** adressés par le
SoC BLE. C'est ce nombre qu'on retrouvera dans la trame WS281x (15 « pixels » ou 15 groupes d'IC), à
comparer avec le nombre d'IC réels compté sur la chute.

### ✅ Pilotage BLE depuis le PC (outil [`../tools/ble_govee.py`](../tools/ble_govee.py))

Le boîtier de banc s'annonce en BLE sous un nom de la forme **`GBK_H618A_xxxx`** (adresse `AA:BB:CC:DD:EE:FF` dans les exemples). ⚠️ Un boîtier déjà installé (`Govee_H618F_xxxx`) est aussi visible : **ne pas le viser** pendant les essais. Adaptateur Bluetooth du PC + `bleak` (Python) suffisent ; le téléphone
doit être déconnecté (une seule connexion BLE à la fois).

GATT : service `00010203-0405-0607-0809-0a0b0c0d1910`, écriture `…2b11` (write without response),
notifications `…2b10`. Paquets de **20 octets**, dernier octet = **XOR** de tous les autres.
Chaque commande est acquittée par `33 <cmd> 00 … xx`.

| Action | Paquet envoyé (avant XOR) | Vérifié |
|---|---|---|
| keep-alive / lire ON-OFF | `AA 01` → réponse `AA 01 01` (=allumé) | ✅ |
| ON / OFF | `33 01 01` / `33 01 00` | ✅ |
| Luminosité (0-100) | `33 04 <n>` ; lecture `AA 04` → `AA 04 64` | ✅ |
| Couleur sur tout le bandeau | `33 05 15 01 RR GG BB 00 00 00 00 00 FF 7F` (masque 15 bits = tous les segments) | ✅ |
| ⭐ **Couleur d'un segment** | `33 05 15 01 RR GG BB 00 00 00 00 00 <masque LE16>` — bit 0 = segment 1 … bit 14 = segment 15 | ✅ seg 1 rouge, 2 vert, 3 bleu, 15 blanc |
| Lire le mode | `AA 05` → `AA 05 15 01` (mode segments) | ✅ |
| **Relire les segments** | `AA A3 00` puis `AA A5 <groupe 1..5>` → `AA A5 g [lum RR GG BB]×3` | ✅ relecture exacte de ce qui a été écrit |
| Scène / DIY / musique | `33 05 04 <id>`, `33 05 0A …`, `33 05 13 <mode> <sensib>` (vus passer côté cloud, pas encore rejoués) | ⏳ |

Ce que le **SoC BLE rapporte au module WiFi** (UART, capturé pendant le test) :

| Action BLE | Trame UART vers le module WiFi |
|---|---|
| ON | `0xC1` état complet avec `report_flag 1` |
| Couleur tout le bandeau | `0xC3 01 RR GG BB 00 00` |
| Luminosité | ⭐ `0xC2 01 <n>` (nouveau type identifié : 50 → `01 32`, 100 → `01 64`) |
| **Couleur d'un segment** | **rien** — les écritures par segment ne sont pas rapportées au WiFi (le cloud les relit avec `AA A5`) |

⭐ **Conséquence pratique** : le boîtier Govee **existant** est pilotable **en local, segments compris,
sans cloud ni clé API**, depuis n'importe quoi qui parle BLE (PC, ESP32 en proxy Bluetooth ESPHome,
intégration HA BLE). C'est un **plan B immédiat** pour « dé-lier » les deux bandeaux : deux boîtiers =
deux adresses BLE = deux entités. Limites : effets = ceux de Govee, débit BLE (pas d'animation pixel
par pixel), portée Bluetooth. Le plan A (ESP32 + WLED) reste celui qui donne la main complète.

### 📉 Test de charge BLE ([`../tools/ble_stress.py`](../tools/ble_stress.py)) — pour un « ambilight » via le boîtier

Rafales d'écritures de segment (`33 05 15 01 RGB … masque`), 1 segment par paquet, PC Windows + bleak.

| Intervalle demandé | Paquets | Acks reçus | Latence médiane | Latence max | Débit **absorbé** par le boîtier |
|---|---|---|---|---|---|
| 100 ms | 60 | 60/60 | 93 ms | 179 ms | 9/s (limité par l'envoi) |
| 25 ms | 60 | 60/60 | 69 ms | 100 ms | 31/s |
| 10 ms | 60 | 60/60 | 191 ms | 379 ms | ~60/s |
| 2 ms | 60 | 60/60 | 244 ms | 511 ms | 77/s (file courte) |
| **10 ms** | **600** | 600/600 | **2,6 s** | 5,4 s | **40/s** |
| 5 ms | 600 | 600/600 | 1,8 s | 3,5 s | 50/s |
| 0 ms | 600 | 600/600 | 3,9 s | **10 s** | 58/s |

Lecture :
- **Aucun paquet perdu**, même à 600 d'affilée : la pile BLE du PC et le boîtier **mettent en file**. Le prix, c'est la **latence** : tout ce qui dépasse ~40-60 paquets/s s'accumule et arrive plusieurs secondes plus tard. Une rafale de 600 a provoqué **une déconnexion BLE** lors d'un essai (le boîtier a coupé).
- Plafond réaliste : **~40 paquets/s en régime continu** (≈ 1 paquet par intervalle de connexion BLE, ~15-25 ms sous Windows). Plus vite = file qui enfle, pas plus d'images.
- ⛔ **Pas d'écriture groupée** : `33 A5 g [lum RGB]×3` (miroir de la lecture `AA A5`) est **ignoré** (pas d'ack, état inchangé). Un paquet = **une couleur**, appliquée aux segments du masque.

Conséquence pour synchroniser le bandeau à un écran **via le boîtier Govee en BLE** :

| Stratégie | Paquets / image | Cadence max (~40 pkt/s) | Verdict |
|---|---|---|---|
| 15 segments, couleurs toutes différentes | 15 | **~2,5 img/s** | ⛔ inutilisable |
| Quantifier en **3-4 zones** (gauche / centre / droite…) via le **masque** | 3-4 | **~10-13 img/s** | 🟠 correct pour de l'ambiance, pas pour du jeu |
| N'envoyer **que les zones qui changent** (seuil ΔRGB) | 0-4 | jusqu'à ~13 img/s, latence ~70-100 ms | 🟠 le mieux qu'on puisse tirer du boîtier |
| **ESP32 + WLED** sur le bandeau, flux **DDP/E1.31** en WiFi (Hyperion, Prismatik, `screen-to-wled`) | — | **30-60 img/s**, pixel par pixel, latence < 50 ms | ⭐ **c'est le plan A**, et la seule voie propre pour un vrai ambilight |

👉 Le boîtier Govee **peut** servir d'ambilight « low-fi » (zones, ~10 img/s) en attendant, mais le
goulot est **dans le firmware Govee** (un paquet par couleur, ~40/s), pas dans le PC. Pour lier
proprement le bandeau à un écran, c'est WLED.

## 8. 🔬 La trame boîtier → bandeau, sniffée avec l'ESP32 (`firmware/sniffer-data`)

Montage : boîtier H618A en marche sur la chute, **DATA → 300 Ω → GPIO 17**, 600 Ω vers GND (pont 5 V → 3,3 V),
masse commune. L'ESP échantillonne la ligne en boucle serrée (interruptions coupées, ~4 ns), puis décode.
Captures : [`mesures/sniff-govee-box-1.txt`](mesures/sniff-govee-box-1.txt), cartographie : [`mesures/sniff-map-2.txt`](mesures/sniff-map-2.txt), [`mesures/sniff-map-music.txt`](mesures/sniff-map-music.txt)
(outil [`../tools/map_govee.py`](../tools/map_govee.py) : pilote le boîtier en BLE et sniffe à chaque état).

### Le protocole physique

| Paramètre | Mesuré | Remarque |
|---|---|---|
| Débit | **800 kbit/s**, Tbit = 1 250 ns | WS281x-like |
| **T0H / T1H** | **≈ 312 ns / 688 ns** | ⚠️ le « 1 » est **court** (WS2811 datasheet 800k : 0,25 / 0,6 µs). NeoPixelBus WS2811 (900/350) et WS2812x (800/450) → **trames corrompues** sur ces IC. Copier 312/938 et 688/562 (env `govee_exact`) |
| Bits par pixel | **24** | trame = **360 bits = 15 pixels** |
| **Pixels par trame** | **15** | = 15 IC sur 15 m ⇒ **1 IC = 6 LED = 1 m** *(mesure initiale sur trame ; le comptage au mur donne **45 IC / 3 IC par m**, cf. [`home-assistant.md`](home-assistant.md) — 3 IC physiques par segment)*. Les « segments » de l'app **sont** les pixels : segment 1 = pixel 0 = début du bandeau côté boîtier |
| Ordre des octets | **B, R, G** (`BRG`) | rouge → `00 42 00`, vert → `00 00 42`, bleu → `42 00 00` |
| Période de trame | **19,5 ms** (51 img/s), ligne basse ~19 ms entre deux trames | le boîtier rafraîchit **en continu**, même sans changement |
| Niveau | ~5 V (teardown H619A) | non mesuré ici |

### Ce que le boîtier envoie selon l'état (valeurs par pixel, RRGGBB)

| État app | Pixel envoyé | Enseignement |
|---|---|---|
| Couleur pleine (R, V ou B), lum 100 | **`42`** sur la composante (66/255) | ⭐ En mode couleur, Govee **plafonne à 26 %** de la puissance. Le bandeau accepte `FF` (vu en scène) : sous WLED il sera **~4× plus lumineux** ⇒ **limiteur de courant obligatoire** (alim 2 A) |
| Blanc | `35 35 35` (53) | plafond blanc encore plus bas (3 canaux) |
| Rouge 80 / 40 / 10 (valeur app 128 / 64 / 16) | `21` / `10` / `04` | **linéaire** : valeur × 66/255, pas de gamma |
| Lum 100 / 75 / 50 / 25 / 10 / 5 / 1 (rouge) | `42` / `35` / `2B` / `1E` / `16` / `14` / `14` | luminosité **non linéaire**, plancher à `14` (20) : la lum 1 % de l'app ≈ 30 % du max |
| Segment n seul | pixel n−1 seul | mapping direct, aucun offset |
| Scène 1 (bougie) | `FF 50 02` → `FE 4F 01` → `FD 4E 00` lentement | couleur unie, fondu lent |
| Scène 2 | 15 pixels **tous différents**, changent à chaque trame | ⭐ le boîtier fait du **vrai pixel par pixel** en scène |
| Scène 3 | balayage arc-en-ciel uni (`FFBD00` → `0002FF`) | |
| Scène 4 / 5 / 6 | uni fixe `3F82AA` / `FC3200` | |
| Musique (mode 4) | VU-mètre **symétrique centré sur les pixels 6-7** (`25 00 00` au centre, `02 00 00` aux bouts) | animation par pixel, d'après le micro du boîtier |

### ✅ Validation ESP32 → bandeau sur la chute de banc

`firmware/test-chenillard`, env **`govee_exact`** (0 = 312/938 ns, 1 = 688/562 ns, 15 px, BRG), **GPIO 16 → DATA
en direct, 3,3 V, sans résistance ni level shifter**, alim Govee 24 V sur la chute : **rouge, vert, bleu nets et
stables sur tous les IC**. Les heures de « bleu dégueu » venaient uniquement des timings NeoPixelBus WS2811
(900/350) et WS2812x (800/450) : ces IC veulent un « 1 » court (≈ 0,6-0,7 µs). Le seuil 3,3 V vs 3,5 V n'a
**pas** empêché de fonctionner sur la chute ; pour 15 m on garde quand même le 74AHCT125 (marge + longueur).

👉 **Pour WLED** : type **WS281x** avec le **bon timing** (si WLED n'a pas de profil 312/688, essayer « WS2811 400 kHz »
non ; il faut un profil 800 kHz à « 1 » court — à tester), **15 pixels par bande de 15 m**, ordre **BRG**,
limiteur réglé sur 2 A pour 30 pixels. Deux bandes = deux bus de 15 pixels.

👉 **Ce que ça ouvre** (plan B documenté, pas prioritaire) : le SoC BLE accepte sur cet UART les
**mêmes paquets 20 octets `AA …`/`33 …` que le protocole Bluetooth Govee** déjà rétro-ingénié
(dépôts `govee_btled`, `Govee-H6127-Reverse-Engineering`, `govee-h6159-…`). Un ESP à la place du
module WiFi pourrait donc piloter le boîtier **en local, segments compris**, sans cloud. Mais ça reste
un pont vers le firmware Govee (effets Govee, pas WLED) ⇒ **le plan A ESP32 + WLED sur le bandeau
reste le plus simple et le plus puissant.**

⚠️ Le log imprime aussi le SSID en clair : ne jamais partager un journal brut sans l'avoir relu.

---

## Photos de référence

Trois photos de cartes Govee ouvertes par d'autres auteurs (carte H6141 chez elektroda, module `H1001-3` du H619A chez spezifisch) ont servi de repère. **Elles ne sont pas reproduites ici** : leur licence n'est pas connue. Voir les liens ci-dessous.

## Sources

- elektroda — *Flashing RTL8710BN T103_V1.0 with LibreTiny* (Govee H61541A1 / carte `H6141V1.0`) : https://www.elektroda.com/rtvforum/topic4095269.html
- spezifisch — *Govee RGB Strip (H619A) Part 1 – Investigation* : https://spezifisch.codeberg.page/posts/2023-03-13/govee-rgb-strip-h619a-part-1-investigation/
- lemonlime0x3C33 — *Govee RGBICWW Smart Table Lamp Teardown* (RTL8710BX + FR8016HA + ZB25VQ16) : https://github.com/lemonlime0x3C33/Govee-RGBICWW-Teardown
- LibreTiny — board T103-V1.0 (pinout RTL8710BX) : https://docs.libretiny.eu/boards/t103-v1.0/ · plateforme RTL8720CF : https://docs.libretiny.eu/docs/platform/realtek-ambz2/
- elektroda — pinout/flash W701-VA2-CG, WBR2/3 (RTL8720CF) : https://www.elektroda.com/news/news4097185.html
- FCC — 2AQA6-H618F (Internal Photos, Test Report) : https://fccid.io/2AQA6-H618F · 2AQA6-H619E (RTL8720CF confirmé, doc 5627324)
- jurassic-marc — *govee-h6159-light-strip-reverse-engineer* (BLE) : https://github.com/jurassic-marc/govee-h6159-light-strip-reverse-engineer
