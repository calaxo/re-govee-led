# 🔬 Décoder le signal du boîtier Govee — procédure de banc

But : brancher une **chute de bandeau** sur l'**ancien boîtier Govee**, regarder ce qui sort, et en
ressortir **5 informations** qui suffisent à le remplacer par un ESP :

1. la **tension d'alimentation** (12 ou 24 V) ;
2. la **nature du signal** (PWM analogique ou trame série adressable) ;
3. l'**amplitude logique** de la ligne data (3,3 / 5 / 12 / 24 V) ;
4. les **timings** (T0H, T1H, période du bit, durée du *reset*) → identifie l'**IC** ;
5. le **format des pixels** (24 ou 32 bits, ordre des couleurs, nb de pixels, taille d'un segment).

Avec ça, **WLED se configure rapidement** et le boîtier Govee part au tiroir.

![Banc de mesure : ancien boîtier Govee + chute de bandeau + sonde](banc-mesure.svg)

---

## 0. ⚠️ Avant de brancher quoi que ce soit

- **Alim d'origine seulement.** Ne pas alimenter le bandeau à l'alim de labo 2,5 A au-delà d'une
  chute de 20-30 cm.
- **Mesurer avant de sonder.** Multimètre en **DC volts** sur la ligne data **par rapport à la masse
  du bandeau** : si l'aiguille monte au-dessus de **5 V**, un analyseur logique branché dessus est
  **mort**. Diviseur (10 kΩ / 2,2 kΩ) ou sonde oscillo **×10** obligatoire.
- **Masse commune** : la masse de la sonde (et plus tard celle de l'ESP) **doit** être celle du
  bandeau/de l'alim. Une mesure sans masse commune donne du bruit et des conclusions fausses.
- **Rien de secteur exposé** : le bloc d'alim Govee reste fermé, on ne travaille qu'en basse tension.

---

## 1. Fiche de relevé (à remplir sur place ; valeurs relevées par l'auteur)

| Info | Où la trouver | Relevé |
|---|---|---|
| Modèle du boîtier **installé** | étiquette / app Govee | **`H618F`** |
| Modèle de l'**ancien** boîtier (banc) | étiquette | **`H618A`** (lu dans son log UART) |
| Tension d'alim (jack) | multimètre DC | **24 V** |
| Courant max de l'alim | étiquette du bloc | **2 A** (48 W pour les 2×15 m) |
| Nb de conducteurs vers le bandeau | connecteur | **3** ⇒ `24V / DATA / GND`, pas de data de secours |
| Marquage des pastilles du bandeau | loupe sur le bandeau | `+ R G B` ? `+ Din GND` ? `12V D1 D2 GND` ? |
| Marquage de l'IC | gratter le silicone d'une **chute** | `_______` |
| LED par section (1 IC) | compter sur la chute | **6 LED** ⇒ 1 pixel = 6 LED (classique en 24 V) *(mesure initiale sur trame : 15 IC ; le comptage au mur donne **45 IC / 3 IC par m**, cf. [`home-assistant.md`](home-assistant.md))* |
| Nb de segments annoncé par l'app | app Govee / relecture BLE `AA A5` | **15** segments logiques par boîtier |
| Amplitude de la data | oscillo | ~5 V (teardown H619A ; non mesurée ici, l'ESP a lu via pont 300/600 Ω) |
| Fréquence / période du bit | **sniffer ESP32** (`firmware/sniffer-data`) | **1 250 ns → 800 kbit/s** |
| T0H / T1H | sniffer ESP32 | **≈ 312 / 688 ns** (min/max haut 179-837 ns) |
| Durée du *reset* entre trames | sniffer ESP32 | ligne basse **~19 ms** entre deux trames (trame toutes les **19,5 ms**, 51 img/s) |
| Bits par pixel | sniffer ESP32 | **24** (trame = **360 bits = 15 px × 24**) |
| Ordre des couleurs | rouge/vert/bleu/blanc via BLE + sniffer | **BRG** : rouge → `00 42 00`, vert → `00 00 42`, bleu → `42 00 00`, blanc → `35 35 35` |

✅ **Relevé fait avec l'ESP32 en analyseur logique** (boîtier H618A en marche, `firmware/sniffer-data`,
capture brute [`mesures/sniff-govee-box-1.txt`](mesures/sniff-govee-box-1.txt)) : **800 kbit/s, T0H 312 ns / T1H 688 ns, 24 bits/pixel, 15 pixels par
trame, ordre BRG, trame toutes les 19,5 ms**. Le boîtier plafonne les couleurs pleines à `0x42` (66/255) et le blanc à
`0x35` (53/255) : c'est **lui** qui limite la puissance, pas le bandeau. ⚠️ Le « 1 » Govee (688 ns) est nettement plus
court que celui des modes WS2811 (900 ns) et WS2812x (800 ns) de NeoPixelBus : ces deux modes ont donné des trames
corrompues sur la chute. L'env `govee_exact` de `firmware/test-chenillard` copie ces timings.

👉 **Déjà déduit du relevé (24 V + 3 fils + 6 LED/IC)** : bandeau **adressable 24 V à data unique**, famille
**WS2811 24 V** ou compatible (UCS1903 / SM16703 en version 24 V) — **1 IC pour 6 LED** (deux groupes de
3 LED en série sur le rail 24 V). Dans WLED : type **WS281x**, 24 V ne change rien au protocole, le
**level shifter 5 V reste obligatoire**. Reste à mesurer : amplitude de la data (attendu ~5 V), timings
(pour confirmer 800 kHz vs 400 kHz), et **nombre de pixels réels par 15 m** = (LED/m × 15) ÷ 6.

⭐ **Le marquage de l'IC est le raccourci le plus rentable** : s'il est lisible, la datasheet donne
tout le reste. La mesure sert alors juste à **confirmer**.

---

## 2. Étape A — PWM analogique ou trame série ? (30 secondes à l'oscillo)

Sonde **×10**, couplage **DC**, base de temps **50 µs/div**, déclenchement front montant.

| Ce qu'on voit à l'écran | Verdict |
|---|---|
| Un **carré régulier** dont le **rapport cyclique change** quand on modifie la luminosité dans l'app, à quelques centaines de Hz / quelques kHz, **sur 3 fils différents** | ➡️ **RGB analogique (PWM)** → aller au **§7** |
| Des **paquets de bits** très rapides (~1 µs par bit) séparés par de **longs silences**, sur **un seul** fil | ➡️ **Adressable** → continuer au §3 |
| Deux fils dont **un est une horloge régulière** | ➡️ famille **SPI** (APA102/SK9822) → §4, table |
| Rien / une tension continue | Mauvais fil, ou boîtier éteint, ou masse pas commune |

---

## 3. Étape B — Cadrer la trame (base de temps lente d'abord)

1. **1 ms/div** puis **250 µs/div** : on doit voir des **rafales** séparées par un **plateau bas**
   (le *reset*). Mesurer :
   - la **période de rafraîchissement** (temps entre deux débuts de rafale) → donne le **FPS** ;
   - la **durée d'une rafale** → `durée ÷ (temps d'un bit) ÷ (bits par pixel)` = **nombre de pixels** ;
   - la **durée du reset** (typiquement **> 50 µs**, souvent 280 µs sur les IC récents).
2. ⭐ **Astuce TDS 210** : régler le **Holdoff** du déclenchement (menu *Trigger*) juste en dessous de
   la période de rafraîchissement → l'oscillo se cale **toujours au début de la trame**, donc sur le
   **1ᵉʳ pixel**. Sans ça on déclenche sur un bit au hasard et rien n'est comparable d'une capture à
   l'autre.
3. **`SINGLE SEQ`** (capture unique) pour figer une trame et travailler aux curseurs dessus.

⚠️ **Limite dure du TDS 210** : **2 500 points** de mémoire. À la résolution nécessaire pour lire les
bits (~20 ns/point), ça fait **~50 µs de fenêtre**, soit **2 à 3 pixels**. C'est **suffisant pour les
timings et l'ordre des couleurs** (§4-5), **insuffisant pour compter 300+ pixels** → c'est là que
l'**analyseur logique ~15 €** (des millions d'échantillons + décodeur **WS281x** dans **PulseView**)
change la vie.

---

## 4. Étape C — Timings du bit → identifier l'IC

Base de temps **1 à 5 µs/div**, curseurs temps sur un « 1 » puis sur un « 0 » :

![Chronogramme : un bit 0 et un bit 1, T0H / T1H / Tbit](timing-bit.svg)

*(Tbit est **constant** : l'information est dans la **largeur** de l'impulsion, ce n'est pas du NRZ.)*

Relever **T0H**, **T1H** et **Tbit**, puis comparer :

| IC | Tension | Bits/pixel | Tbit (~) | T0H / T1H (~) | Signe distinctif |
|---|---|---|---|---|---|
| **WS2812B / SK6812** | 5 V | 24 (32 si RGBW) | 1,25 µs | 0,4 / 0,8 µs | le classique 5 V, 3 fils |
| **WS2811** | 5 ou **12 V** | 24 | 1,25 µs (ou 2,5 en mode 400 k) | 0,5 / 1,2 µs | souvent **3 LED par IC** ⇒ « segments » |
| **WS2815** | **12 V** | 24 | 1,25 µs | 0,3 / 1,09 µs | ⭐ **2 lignes data (DI + BI de secours)** ⇒ le fil « en trop » |
| **WS2814 / UCS2904** | **24 V** | **32** (RGBW) | 1,25 µs | 0,3 / 0,9 µs | 24 V **et** 4 canaux, data de secours |
| **TM1814** | **24 V** | **32** (RGBW) | 1,25 µs | 0,35 / 0,75 µs | ⚠️ **logique INVERSÉE** + **trame de réglage de courant** en tête. Type de bus dédié dans WLED |
| **GS8208** | **12 V** | 24 | 1,25 µs | 0,3 / 0,9 µs | 12 V, compatible « WS2811-like » |
| **UCS1903** | 5/12 V | 24 | ~2,0-2,5 µs | 0,5 / 1,5 µs | **plus lent** que les WS |
| **SM16703 / SM16704** | 5/12 V | 24 | 1,25 µs | 0,3 / 0,9 µs | très courant en OEM chinois |
| **APA102 / SK9822** | 5 V | 32 | — | — | **2 fils** (CLK + DATA), pas de timing critique |
| **UCS512 & co (DMX512)** | 12/24 V | — | 4 µs/bit (**250 kbaud**) | — | trames **UART 250 k** avec un **break** ⇒ c'est du **DMX**, pas du WS |

👉 **Deux discriminants qui vont vite** :
- **24 V + 4 conducteurs + 32 bits/pixel** ⇒ très probablement **TM1814 ou WS2814** (le duo standard
  des bandeaux « RGBIC 24 V » du commerce). ⚠️ Si c'est du **TM1814**, la logique est **inversée** :
  sans le bon type de bus dans WLED, le bandeau reste éteint ou fait n'importe quoi — et on croit à
  tort que le décodage est raté.
- **12 V + 4 conducteurs (`12V / DI / BI / GND`)** ⇒ **WS2815** (le fil `BI` est la **data de secours**
  qui permet à la chaîne de continuer si une LED meurt). Côté ESP on ne câble que `DI`.

⚠️ **Les timings tolèrent ±150 ns** : plusieurs IC de la table sont *interchangeables* en pratique.
Si deux candidats collent, **essayer les deux dans WLED** est plus rapide que de trancher à l'oscillo.

---

## 5. Étape D — Ordre des couleurs et bits par pixel (la méthode « états connus »)

C'est ici que l'**ancien boîtier** devient un vrai instrument : on lui fait afficher des états
**dont on connaît la valeur numérique**, et on lit la trame.

| Consigne dans l'app | Ce qu'on doit voir dans le 1ᵉʳ pixel | Ce qu'on apprend |
|---|---|---|
| **Rouge plein, luminosité 100 %** | un octet à `0xFF` (8 bits « 1 » d'affilée), les autres à `0x00` | ⭐ **la position de l'octet R** ⇒ `RGB` vs `GRB` vs `GRBW`… |
| **Vert plein 100 %** | l'octet `0xFF` **se déplace** | position de **G** |
| **Bleu plein 100 %** | idem | position de **B** ⇒ l'ordre est déterminé |
| **Blanc plein 100 %** | 3 octets `0xFF`… **ou 4** | ⭐ **présence d'un canal W** ⇒ **32 bits/pixel** |
| **Rouge à 50 %** | l'octet passe à ~`0x80` (ou moins si l'app applique une courbe gamma) | la luminosité est-elle faite **dans la valeur** (⇒ on la refera pareil) |
| **Un seul segment allumé** | N pixels non nuls puis des `0x000000` | ⭐ **taille d'un segment en pixels** (souvent 1 IC pour 3 LED) |
| **Tout éteint (OFF)** | plus de trame du tout, ou trames de zéros | comment le boîtier « éteint » |

💡 **Compter à la main est faisable** : 24 bits = 24 largeurs d'impulsion à lire sur l'écran. Fastidieux
mais gratuit. Avec l'analyseur logique, **PulseView décode la trame en clair** (« Pixel 0 : R=255
G=0 B=0 ») — c'est **le** gain de confort de l'achat à 15 €.

⚠️ **Piège du nombre de bits** : si on prend un IC **32 bits** pour du **24 bits**, les couleurs
**décalent progressivement** le long du bandeau (chaque pixel « vole » 8 bits au suivant) → un dégradé
qui n'a rien à voir avec la consigne. **Ce symptôme signe un canal W oublié.**

---

## 6. Étape E — Reproduire avec WLED (la validation)

Sur la **chute de bandeau**, ESP32 + WLED :

| Réglage WLED | À remplir avec |
|---|---|
| *LED type* | l'IC trouvé au §4 (WLED liste WS281x, SK6812/RGBW, **TM1814**, WS2801, APA102, PWM…) |
| *Color order* | l'ordre du §5 (`GRB` par défaut, souvent faux) |
| *Length* | nb de pixels (chute : compter à l'œil) |
| *Data GPIO* | une broche libre (⭐ ESP32 : utiliser le **RMT**, ce que WLED fait par défaut) |
| *Max current* | l'ampérage de l'**alim Govee** (limiteur actif) |

**Test de recette** : un pixel rouge qui se déplace pixel par pixel. Si le mouvement est propre et la
couleur juste ⇒ le protocole est **compris**. On peut passer aux 15 m.

### Symptôme → cause probable

| Symptôme | Cause la plus fréquente |
|---|---|
| Rien du tout | mauvais *LED type* (⚠️ **TM1814 = logique inversée**), data pas branchée sur `DI` (mais sur `BI`), pas de masse commune |
| Couleurs permutées (rouge ↔ vert) | *Color order* (`GRB` vs `RGB`) |
| Couleurs qui **glissent** le long du bandeau | 24 bits configurés pour un IC **32 bits** (canal W) |
| 1ᵉʳ pixel juste, les suivants aléatoires | **niveau logique trop bas** ⇒ **level shifter** (74AHCT125) |
| Scintillement aléatoire | masse commune / alim insuffisante / fil de data trop long ou non blindé |
| Les LED du bout **rougissent** | **chute de tension** ⇒ ré-injecter `V+`/`GND` |
| Ça marche 30 s puis ça plante | alim saturée (limiteur *Max current* pas réglé) |

---

## 7. Cas « RGB analogique » (si le §2 a conclu PWM)

Beaucoup plus simple, mais à relever quand même :

1. **Fréquence PWM** et **rapport cyclique** à 25 / 50 / 100 % de luminosité → on saura si l'app
   applique une **courbe gamma** (le rapport cyclique n'est pas proportionnel).
2. **Sens du commutateur** : sur un bandeau RGB, le `V+` est **commun** et le boîtier **tire les
   couleurs vers la masse** (MOSFET **low-side**, canal N). ⇒ Côté ESP : **3 MOSFET N logic-level**
   (grille = GPIO PWM, drain = fil de couleur, source = masse commune).
3. ⭐ **« Dé-lier » les deux bandeaux = 6 canaux PWM** (3 par bandeau). Un ESP32 a largement assez de
   canaux LEDC ; un module **4 canaux** ne suffit pas → en prendre **deux**, ou **2 ESP** (recommandé).
4. Côté logiciel : WLED sait faire de l'**analogique RGB**, ESPHome aussi (`rgb` + 3 `ledc`).
5. ⚠️ **Fréquence PWM trop basse** = scintillement visible à la caméra du téléphone (et à l'œil en
   vision périphérique). Viser **≥ 1 kHz**, plutôt **2-20 kHz**.

---

## 8. Ce qui reste à décider après la mesure

- **2 ESP** (recommandé) vs 1 ESP à 2 sorties → cf. §« Vérité n°3 » du [README](../README.md).
- **WLED** (effets + HA natif) vs **ESPHome** (scriptable, homogène avec le reste de la maison).
- **Où** se logent les ESP + le level shifter (boîtier imprimé, à l'emplacement du boîtier Govee
  pour réutiliser le passage de câble et le jack d'alim).
- Faut-il **ré-injecter l'alim** à mi-bandeau (à décider **après** avoir vu un blanc plein sur 15 m).

---

## Références utiles

- **WLED** : documentation *LED types / color order / current limiter*, et son forum — la base de
  connaissance de référence sur les IC de bandeau (dont les cas TM1814 et 24 V).
- **PulseView / sigrok** : décodeur `ws281x` intégré (donne directement les valeurs RGB par pixel).
- Datasheets **WS2811 / WS2812B / WS2815 / WS2814 / TM1814 / SK6812 / GS8208 / UCS1903**.
