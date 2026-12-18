# wifi-test — piloter le bandeau Govee 24 V par WiFi (test au mur)

ESP32 sur batterie USB, **deux fils** vers le bandeau, page web sur le téléphone, API HTTP depuis le
PC, reflash OTA. Timings et ordre **relevés sur le boîtier Govee** : 0 = 312/938 ns, 1 = 688/562 ns,
BRG, 15 pixels par bande de 15 m (1 IC = 6 LED = 1 m) *(mesure initiale sur trame ; le comptage au mur
donne **45 IC / 3 IC par m**, cf. `../../docs/home-assistant.md`)*.

## Câblage au boîtier mural (2×15 m)

```
 Boîtier Govee ── 24V ───────────────► bandeau   (on garde : c'est lui qui alimente)
               ── GND ───────┬───────► bandeau
                             └──────── GND ESP32          ⭐ masse commune
               ── DATA ──✂ débranché (pin sorti du connecteur ou fil coupé côté boîtier)
 ESP32 GPIO16 ───────────────────────► DATA du bandeau (côté bandeau, fil court)
 ESP32 USB ◄── batterie externe
```

- ⚠️ **La DATA du boîtier Govee ne doit plus toucher le bandeau** pendant le test : deux émetteurs sur
  la même ligne, c'est un conflit et le 5 V du boîtier peut abîmer le GPIO.
- Le 24 V ne touche jamais l'ESP. Seulement GND et DATA.
- Si les deux bandes de 15 m partent du même boîtier, brancher **une seule** DATA pour commencer.
  La seconde ira sur un autre GPIO plus tard (2 bus).
- Sans level shifter : validé sur la chute en 3,3 V direct. Si des pixels lointains scintillent sur
  15 m, ajouter le **74AHCT125** (voir `../../docs/boitier-govee-hardware.md`).

## Flasher

```
cp src/secrets.h.example src/secrets.h      # puis remplir SSID / mot de passe / IP fixe
pio run -e usb -t upload                     # 1re fois, par le câble (COM4)
pio run -e usb                               # ensuite : compiler, puis pousser par HTTP :
curl -F "firmware=@.pio/build/usb/firmware.bin" http://192.0.2.224/update
```

⚠️ `pio run -e ota -t upload` (ArduinoOTA/espota) **n'a pas marché chez l'auteur** : son réseau des objets
connectés est isolé, l'ESP ne peut pas ouvrir de connexion TCP vers le PC. L'ESP répond à l'invitation UDP
mais la connexion retour n'arrive jamais (`tools/ota_push.py` l'a montré). D'où la mise à jour **poussée**
par HTTP sur `/update`, qui va dans le sens autorisé. Sur un réseau à plat, l'OTA classique devrait suffire
(❓ non essayé).

IP fixe d'exemple : **192.0.2.224** (à adapter dans `secrets.h`), nom **govee-test.local**.

## Utiliser

- Téléphone / PC : http://192.0.2.224/ → boutons couleurs, OFF, chenillard, arc-en-ciel, luminosité,
  nombre de pixels, et un bouton par pixel (couleur choisie dans le sélecteur).
- Ligne de commande :

```
curl "http://192.0.2.224/set?rgb=FF0000"         # tout rouge
curl "http://192.0.2.224/seg?n=7&rgb=0000FF"     # pixel 7 en bleu
curl "http://192.0.2.224/segs?v=FF0000,00FF00,0000FF"   # pixels 1,2,3 ; le reste noir
curl "http://192.0.2.224/bright?v=255"           # pleine puissance (⚠️ 4× le plafond Govee)
curl "http://192.0.2.224/pixels?n=15"
curl "http://192.0.2.224/chase"   /rainbow   /off
curl "http://192.0.2.224/status"
curl "http://192.0.2.224/timing?t=ws2812x"   # tester d'autres timings à chaud : govee (défaut),
                                               # ws2812x (= WLED « WS281x »), ws2811, 800k, sk6812, ws2805, 400k
```

`/timing` sert à savoir si **WLED d'origine** (timings WS2812x, 800/450 ns) pilote ces IC : si `t=ws2812x`
donne des couleurs justes sur 15 m, WLED s'installe tel quel ; sinon → ESPHome avec timings sur mesure
(`../../esphome/govee-bandeaux.yaml`).

Luminosité par défaut **64/255** = le plafond que Govee applique (0x42). À 255 le bandeau tire
environ 4× plus : l'alim 24 V 2 A tient 30 pixels à fond en théorie (≈ 6 LED × 15 × 2 bandes), mais
monter progressivement et surveiller l'échauffement de l'alim.

## Ce qu'on veut apprendre au mur

1. Le rouge plein atteint-il le **bout des 15 m** sans faiblir ni scintiller (3,3 V direct, 15 m) ?
2. Le **chenillard** compte-t-il bien **15 pixels** par bande ?
3. À `bright=255`, blanc plein : l'alim tient-elle, les LED du bout rougissent-elles (chute de tension) ?
4. Les deux bandes sont-elles bien **séparées** électriquement (une seule s'allume) ou en Y ?
