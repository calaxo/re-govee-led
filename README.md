# re-govee-led

**English summary.** Notes, measurements and firmware for replacing the controller box of a Govee H618F
RGBIC LED strip set (2 x 15 m, 24 V, single-wire addressable data) with an ESP32 running ESPHome. The
data signal was measured on the author's own device (800 kbit/s, 24 bits per pixel, BRG colour order,
0 = 312/938 ns, 1 = 688/562 ns, 45 ICs per 15 m strip); the repository contains the ESPHome configuration,
three small PlatformIO firmwares (logic-analyser sniffer, test chaser, Wi-Fi test), Python tools, and
hardware/protocol notes. It works on the author's installation; **nothing has been reproduced by anyone
else**, and the strip IC was never identified by its marking. Independent project, not affiliated with
Govee. MIT licence. **Mains/low-voltage warning: the strips run on 24 V, read "Avertissement" first.**

## Avertissement électrique et sécurité

- Les bandeaux sont alimentés en **24 V** (alimentation d'origine 24 V / 2 A pour 2 x 15 m). Le **24 V ne doit
  jamais toucher l'ESP** ni un analyseur logique : seules la masse et la ligne DATA sont reliées à l'ESP.
- La ligne DATA du boîtier d'origine est à environ 5 V (valeur de la littérature, non mesurée ici, ❓). Ne reliez
  pas directement un analyseur logique ou un GPIO à 3,3 V à une ligne dont vous ne connaissez pas la tension :
  mesurez d'abord au multimètre, utilisez un pont diviseur (`firmware/sniffer-data` utilise 300 Ω / 600 Ω).
- **Masse commune obligatoire** entre l'ESP, l'alimentation et le bandeau.
- **Ne branchez jamais deux émetteurs sur la même ligne DATA** (boîtier d'origine et ESP) : le 5 V du boîtier
  peut abîmer le GPIO de l'ESP.
- Un blanc plein sur 90 IC peut dépasser ce que supporte l'alimentation d'origine : le boîtier Govee limite les
  couleurs pleines à 26 % de la puissance, ESPHome ne limite rien. Montez la luminosité progressivement et
  surveillez l'échauffement de l'alimentation et des câbles.
- Ne travaillez que sur la partie basse tension ; ne rouvrez pas le bloc d'alimentation secteur.
- Garder le boîtier d'origine tant que le remplacement n'a pas tenu : le retour arrière est alors un simple
  rebranchement.
- Le firmware `wifi-test` expose une page web et une mise à jour (`/update`) **sans authentification** : ne
  l'utilisez que sur un réseau de confiance. Le firmware ESPHome active aussi `web_server` sans mot de passe
  (à retirer en production, voir le YAML).

## Ce que c'est

Le contrôleur Govee H618F (ou H618A) pilote deux bandeaux RGBIC de 15 m. Dans l'application, les deux
bandes font toujours la même chose et ne se séparent pas, et les interfaces locales de Govee n'exposent ni
les segments ni les scènes DIY (voir « Pourquoi remplacer le boîtier »). Ce projet :

1. relève ce que le boîtier envoie au bandeau (signal DATA, un fil) et ce qui se passe à l'intérieur du boîtier ;
2. le remplace par un **ESP32 + ESPHome** : deux bus indépendants de 45 IC, effets, flux de pixels à haute
   cadence (E1.31 / UDP WLED), entités Home Assistant, ambilight optionnel (Hyperion).

## Pourquoi remplacer le boîtier

Selon les mesures de l'auteur sur le H618A de banc, c'est le **SoC Bluetooth** du boîtier qui génère la trame
vers le bandeau ; le module Wi-Fi n'est qu'un pont UART vers le cloud. Reflasher le module Wi-Fi ne donne donc
pas la main sur les LED (conclusion cohérente avec trois démontages publiés d'autres boîtiers Govee, cités dans
[`docs/boitier-govee-hardware.md`](docs/boitier-govee-hardware.md)). Le bandeau, lui, ne contient rien de
propriétaire : un fil DATA, un 24 V, une masse. D'où le choix de remplacer le boîtier plutôt que de le contourner.

Le « mode LAN » du boîtier de banc de l'auteur était désactivé côté serveur (`lanSwitch: 0` dans son journal) ;
les capacités de l'API LAN de Govee sont décrites ici d'après la documentation et des essais de l'auteur avec un
pont tiers, et l'auteur n'a pas retesté cette API (❓).

## Matériel

| Élément | Détail |
|---|---|
| Bandeaux | Govee H618F, 2 x 15 m, 24 V, 3 conducteurs (`24V / DATA / GND`), **6 LED par IC**, **45 IC par 15 m** (comptage de l'auteur) |
| Alimentation | celle d'origine, 24 V / 2 A |
| Microcontrôleur | **ESP32-S3 N16R8** (`esp32-s3-devkitc-1`), alimenté en 5 V par un module buck 7-100 V → 5 V branché sur l'alim 24 V |
| Level shifter | **74AHCT125N** alimenté en 5 V (canal 1 = bande haut, canal 2 = bande bas), puis **330 Ω** en série sur chaque DATA |
| Banc de mesure | un ancien boîtier **H618A**, une chute de bandeau, un second ESP32 (analyseur logique), un adaptateur USB-série 3,3 V pour lire l'UART du module Wi-Fi |

Câblage final :

```
 24 V ──► bandeaux haut et bas (V+)            24 V ──► buck ──► 5 V ──► ESP32-S3 (5V) et 74AHCT125 (VCC)
 GND commun : alimentation, bandeaux, ESP32, 74AHCT125
 GPIO16 ──► 74AHCT125 1A ─ 1Y ──[330 Ω]──► DATA bande haut      (1OE à la masse)
 GPIO17 ──► 74AHCT125 2A ─ 2Y ──[330 Ω]──► DATA bande bas       (2OE à la masse)
```

Détails du brochage du 74AHCT125 et pièges rencontrés : [`docs/home-assistant.md`](docs/home-assistant.md).

## Signal mesuré

Mesures faites sur l'appareil de l'auteur (boîtier H618A de banc en marche), avec un **ESP32 transformé en
analyseur logique** ([`firmware/sniffer-data`](firmware/sniffer-data/)), captures dans
[`docs/mesures/`](docs/mesures/).

| Paramètre | Valeur mesurée |
|---|---|
| Débit | 800 kbit/s (Tbit = 1 250 ns) |
| T0H / T1H | ≈ 312 ns / 688 ns (le « 1 » est court par rapport à WS2811 / WS2812x) |
| Bits par pixel / ordre des octets | 24 / **B, R, G** (`BRG`) |
| Période de trame | ≈ 19,5 ms (≈ 51 trames/s), rafraîchissement continu |
| Plafond des couleurs du boîtier | couleur pleine = `0x42` (66/255, 26 %), blanc = `0x35` ; luminosité non linéaire, plancher à `0x14` |

Conséquences : les timings WS2811 / WS2812x de la bibliothèque NeoPixelBus **corrompent la trame** sur ces IC ;
ESPHome (`esp32_rmt_led_strip`) permet de fournir les quatre durées. Sous ESPHome le bandeau est **environ
4 fois plus lumineux** que sous le boîtier d'origine à valeur égale : attention à l'alimentation.

Ce qui n'est **pas** établi :

- ❓ **Le nombre de pixels par trame du boîtier d'origine.** Chaque circuit (IC) pilote 6 LED, et il y en a 3 par mètre :
  une bande de 15 m en compte donc **45**, comptés au mur par l'auteur et pilotés tels quels par le firmware ESPHome.
  La première trame relevée au banc (ancien boîtier H618A, fenêtre de 45 ms) ne comptait pourtant que 360 bits, soit
  **15 pixels**. L'auteur l'explique par les **15 segments logiques** de l'application Govee (3 IC par segment), mais
  aucune capture conservée ne montre comment le boîtier mural (H618F) envoie 15 couleurs à 45 IC.
- ❓ **La référence de l'IC du bandeau** : jamais lue sur la puce. L'hypothèse de travail est un IC de la famille
  WS2811 en version 24 V, déduite des timings, de la tension et des 6 LED par IC.
- ❓ **L'amplitude de la ligne DATA** : non mesurée à l'oscilloscope. Le montage de captures l'a lue à travers un pont
  300/600 Ω, et la valeur « ~5 V » vient d'un démontage publié d'un autre modèle. La procédure oscilloscope est décrite
  dans [`docs/decodage-signal.md`](docs/decodage-signal.md) ; aucun relevé oscilloscope n'est conservé dans ce dépôt.
- ❓ Le comportement d'autres modèles Govee de la même famille.

## Firmware ESPHome

[`esphome/govee-bandeaux.yaml`](esphome/govee-bandeaux.yaml), mode d'emploi : [`esphome/README.md`](esphome/README.md).

- deux bandes de 45 IC (GPIO16, GPIO17), ordre BRG, timings 312/938 ns et 688/562 ns ;
- effets (arc-en-ciel, balayage, scanner, scintillement, bougie, respiration…) et trois effets « maison » :
  `Segments` (15 couleurs, comme le boîtier d'origine), `Zones` (plages de pixels), `Repères` (aide au repérage) ;
- flux E1.31 (univers 1 et 2) et UDP WLED (port 21324) pour les gros débits ;
- lumière virtuelle `Ambilight` de 90 pixels ;
- actions Home Assistant `set_segments` et `paint`.

Pas de composant externe : seulement des composants intégrés à ESPHome. Le fichier a été validé avec
`esphome config` (voir le rapport de publication), pas recompilé pour cette publication.

## Intégration Home Assistant

Entités, actions, scripts, ambilight : [`docs/home-assistant.md`](docs/home-assistant.md) et
[`docs/ambilight.md`](docs/ambilight.md).

## Contenu du dépôt

| Dossier | Contenu |
|---|---|
| `esphome/` | configuration ESPHome du firmware final, `secrets.yaml.example` |
| `firmware/sniffer-data/` | ESP32 en analyseur logique : période du bit, T0H/T1H, bits par pixel, nombre de pixels, octets (PlatformIO) |
| `firmware/test-chenillard/` | test ESP32 → bandeau (chenillard, ordre des couleurs au clavier, plusieurs profils de timings dont `govee_exact`) |
| `firmware/wifi-test/` | pilotage Wi-Fi d'une bande avec les timings Govee : page web, API HTTP, OTA ; sert aux essais |
| `tools/` | outils Python : pilotage BLE du boîtier (`ble_govee.py`, `ble_stress.py`, `map_govee.py`), capture et décodage de l'UART du module Wi-Fi (`uart_sniff.py`, `uart_decode.py`), test de l'API ESPHome et des flux UDP (`esphome_api_test.py`, `wled_udp_test.py`), Home Assistant et Hyperion (`paint.py`, `ambilight_layout.py`, `hyperion_apply_layout.py`, `layout-editor.html`), OTA ArduinoOTA minimal (`ota_push.py`) |
| `docs/` | matériel du boîtier, procédure de mesure, Home Assistant, ambilight, schémas SVG |
| `docs/mesures/` | captures du sniffer et sorties décodées de l'UART (sans identifiants) |

Dépendances installées par vous, non incluses : ESPHome (la configuration finale utilise son composant
`esp32_rmt_led_strip`, sans bibliothèque tierce), PlatformIO avec [NeoPixelBus](https://github.com/Makuna/NeoPixelBus)
(LGPL-3.0, utilisée seulement par les deux firmwares d'essai `test-chenillard` et `wifi-test`), et pour les outils Python `bleak`, `pyserial`, `aioesphomeapi`.

## Puissance

Alimentation d'origine 24 V / 2 A pour 90 IC. Le boîtier plafonne les couleurs à 26 % ; sous ESPHome, rester
à 50 % de luminosité ou moins en blanc plein sur les 90 IC et monter en surveillant l'alimentation. Chute de
tension sur 15 m : le 24 V y est peu sensible ; si les IC du bout rougissent, ré-injecter 24 V et masse (non
nécessaire dans l'installation de l'auteur, ❓ pas testé en blanc plein prolongé).

## Limites connues

- Installation unique, celle de l'auteur : **aucune reproduction extérieure**. Les valeurs de timings ont été
  relevées sur un boîtier H618A et appliquées à des bandeaux de H618F ; l'auteur n'a pas capturé la trame du boîtier H618F.
- Le firmware `wifi-test` et `test-chenillard` datent des essais ; ils ne sont pas maintenus.
- Ambilight : la vidéo décodée en matériel sur la TV de l'auteur n'est pas capturable (image noire) ; seuls menus
  et écran de veille sont suivis. Voir [`docs/ambilight.md`](docs/ambilight.md).
- Pas de limiteur de courant dans ESPHome pour les bandes adressables.
- Les commandes Bluetooth « scène », « DIY » et « musique » du boîtier d'origine ont été repérées dans des journaux
  mais **jamais rejouées** ; elles sont documentées à titre de curiosité.
- Les documents décrivent des essais sur un matériel précis ; les remarques « marche chez l'auteur » ne valent pas
  garantie ailleurs.

## Cadre légal et marque

Projet indépendant, sans lien avec Govee ; la marque n'est citée que pour désigner l'appareil. Le dépôt ne contient aucun code, firmware ni clé du fabricant et ne contourne aucune protection. Le protocole du signal DATA vient de mesures faites sur l'appareil de l'auteur ; pour la partie Bluetooth, le projet s'appuie aussi sur des projets libres de rétro-ingénierie cités dans [`docs/boitier-govee-hardware.md`](docs/boitier-govee-hardware.md). L'observation du fonctionnement d'un programme par son utilisateur légitime est permise (directive 2009/24/CE, article 5, paragraphe 3 ; code de la propriété intellectuelle, article L. 122-6-1, III). Ce texte n'est pas un avis juridique.

## Projets liés

- Un pont Bluetooth Low Energy → MQTT pour le contrôleur H618F d'origine (plan B qui garde le boîtier) :
  `govee-ble-mqtt`, du même auteur.

## Licence

[MIT](LICENSE) © 2026 calaxo. Les photos de cartes d'autres auteurs ne sont volontairement pas reproduites.

## Projet lié

[govee-ble-mqtt](https://github.com/calaxo/govee-ble-mqtt) : l'étape d'avant, quand le boîtier Govee était encore en place (pont Bluetooth vers MQTT pour Home Assistant, archivé).
