# test-chenillard — l'ESP32 parle-t-il au bandeau Govee ?

Premier test « pixel sacrificiel » : l'ESP32 attaque **directement** la data du bandeau en 3,3 V, sans
level shifter, sur la **chute de banc** uniquement. But : voir un pixel rouge avancer et trouver
l'ordre des couleurs. Si ça marche ici, on ajoute le 74AHCT125 pour les 15 m.

## Câblage (3 fils, c'est tout)

```
 Alim de labo 24 V ──(+)──► 24V du bandeau
                   ──(−)──► GND du bandeau ──────┐
                                                 ├── GND ESP32   ⭐ masse commune
 ESP32 (USB du PC) ─ GPIO16 ──[330 Ω]──► DATA du bandeau (entrée, côté début de la chute)
```

- ⚠️ **Le 24 V ne touche jamais l'ESP.** Seulement GND et DATA.
- ⚠️ **Débrancher le boîtier Govee** de la chute : deux sources sur la même ligne data = conflit, et
  la sortie 5 V du boîtier peut abîmer le GPIO de l'ESP.
- Alim de labo réglée à **24,0 V**, limite de courant **0,5 A** pour ~20 LED (l'alim Govee 2 A marche
  aussi, mais on perd la lecture du courant). Vérifier au multimètre **avant** de brancher le bandeau.
- La 330 Ω en série protège l'IC et calme les réflexions. 220 à 470 Ω, ce qu'il y a dans le tiroir.
- Brancher **l'alim du bandeau d'abord**, l'ESP ensuite. Débrancher dans l'ordre inverse.
- Sens de la chute : la data entre par le côté **DIN / DI** (flèche sur le bandeau, ou le côté qui
  était relié au boîtier). Dans l'autre sens il ne se passe rien, c'est normal.

## Flasher

```
cd firmware/test-chenillard
pio run -t upload -t monitor          # env par défaut : 800 kbps WS2811, GPIO16, 8 pixels
pio run -e ws2811_400k -t upload      # seulement si rien ne bouge à 800 k
```

Port : **COM5** (devkit ESP32-WROOM CH340). Adapter `upload_port` sinon.

## Lire le résultat

| Ce que tu vois | Conclusion |
|---|---|
| Pixel 0 rouge, vert, bleu, blanc dans l'ordre, puis un rouge qui avance | ⭐ **Gagné** : WS2811-class 800 k, ordre RGB, le 3,3 V suffit sur la chute |
| Les couleurs sont là mais permutées (vert quand il dit rouge…) | Taper `1`…`6` dans le moniteur jusqu'à ce que `r` donne du rouge → **noter l'ordre** |
| Le pixel 0 est juste, les suivants aléatoires ou scintillent | Niveau 3,3 V limite → c'est exactement pour ça qu'on prendra le **74AHCT125** |
| Rien du tout | Vérifier masse commune, sens DIN, alim 24 V présente ; puis essayer `ws2811_400k` |
| Ça s'allume mais n'importe comment, couleurs qui glissent | IC 32 bits (RGBW) improbable en 3 fils 24 V, mais possible : à revoir avec la trame du boîtier à l'oscillo |

Touche `n` : pixel 0 seul en blanc → **compter les LED allumées** = LED par IC (attendu : 6).
Touche `c` : le chenillard, compter combien de pixels s'allument sur la chute avant de « sortir » →
nombre d'IC sur la chute (le firmware envoie 8 pixels, les IC en trop ignorent).

## Après

- Ordre + nombre de pixels → à reporter dans `../../docs/decodage-signal.md` (fiche de relevé §1).
- Étape suivante : **WLED** sur le même ESP, même GPIO16, type WS281x, l'ordre trouvé, puis le
  74AHCT125 et une vraie bande de 15 m.
