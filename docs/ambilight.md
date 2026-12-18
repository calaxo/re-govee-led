# Ambilight : l'image d'une TV sur les bandeaux

Cette partie est **optionnelle** et dépend de matériel et de logiciels tiers. Elle a fonctionné chez
l'auteur pour les menus et l'écran de veille de sa TV, **pas pour la vidéo** (voir « Limites »).

## La chaîne

```
 TV Android ── grabber Android (APK, via ADB) ──► Hyperion.ng (conteneur Docker sur un serveur)
                                                     │ éditeur de layout : pixel ↔ zone d'écran
                                                     ▼ UDP WLED (port 21324) ou E1.31 univers 1
                                               ESP32 ESPHome (lumière « Ambilight », partition de 90 px)
                                               ├── bande haut  (px 1-45)
                                               └── bande bas   (px 46-90)
```

| Maillon | Rôle |
|---|---|
| Lumière `Ambilight` (dans le YAML) | une bande virtuelle de 90 px qui enchaîne haut puis bas, avec les effets « Flux WLED UDP » et « Flux E1.31 » |
| Hyperion.ng | reçoit l'image, calcule la couleur de chaque zone, envoie les 90 pixels à 30-60 img/s |
| Grabber sur la TV | capture l'écran Android et l'envoie à Hyperion |

## Réglages qui comptent

- **Périphérique LED** dans Hyperion : type **E1.31** (`udpe131` dans Hyperion 2.2 ; un type `e131` inexistant retombe
  silencieusement sur un périphérique factice et seul le journal le dit) vers l'adresse de l'ESP, univers 1, **90 LED**,
  ordre **RGB** (l'ESP gère le BRG des IC). Variante : type **WLED** (UDP raw), port 21324.
- **Layout** : l'éditeur avancé d'Hyperion donne pour chaque pixel un rectangle `hmin hmax vmin vmax` (en
  fraction de l'image). [`../tools/layout-editor.html`](../tools/layout-editor.html) permet de le dessiner
  dans un navigateur ; [`../tools/hyperion_apply_layout.py`](../tools/hyperion_apply_layout.py) l'applique par l'API JSON
  d'Hyperion (adresse et mot de passe par variables d'environnement). Un exemple (celui de l'auteur, propre à sa
  pièce et à sa TV) est dans [`exemples/hyperion-layout-exemple.json`](exemples/hyperion-layout-exemple.json).
- **Priorité** de la source : Hyperion 2.2 refuse les images hors de 100-199. Le grabber `abrenoch` a 50 par
  défaut (incompatible), le grabber `hyperion-android-reborn` 100.
- **Ne jamais laisser un effet tourner sur `bande_haut` / `bande_bas` pendant que l'Ambilight est allumé** :
  les deux écrivent les mêmes pixels et la bande clignote. Le YAML éteint les deux bandes à l'allumage de l'Ambilight.
- Layout validé par l'auteur : bande haut px 6-21 → bord haut de l'écran, bande bas px 18-34 → bord bas, tous les
  autres pixels noirs. Lissage 200 ms à 25 Hz, gamma 1,5.

## Grabbers Android essayés

| Grabber | Remarque |
|---|---|
| `abrenoch/hyperion-android-grabber` v1.0 | protocole Protobuf (port 19445) ; priorité par défaut 50 refusée par Hyperion.ng ; la sauvegarde des réglages est « tout ou rien » (un champ numérique invalide empêche tout enregistrement) |
| `evanwhitt/hyperion-android-reborn` v4.1.1 | FlatBuffers (port 19400), priorité 100, mode de capture « Codec (compatibilité) » ; retenu |

## Limites (constatées par l'auteur)

- La vidéo décodée en matériel sur sa TV (Realtek, Android TV dégoogleisée) passe par un plan que la capture d'écran
  Android ne voit pas : image **noire** pour Jellyfin, YouTube, etc. Menus, écran de veille et interface sont capturés.
  Le mode « Codec » du grabber reporte le problème (il réserve un codec matériel et a cassé la lecture YouTube).
  Jellyfin n'a pas de DRM : ce n'est donc pas de la protection de contenu mais la couche d'affichage de la TV. Les services à DRM restent noirs de toute façon.
- Décision de l'auteur : pas de lecteur externe ni de boîtier de capture HDMI. Pistes non essayées (❓) : caméra face à
  l'écran (Universal Ambient Light sur un téléphone, HyperVision sur Raspberry Pi), ou grabber HDMI USB (qui marche
  avec tout sauf DRM).
- Latence et fiabilité d'une chaîne à cinq maillons : non mesurées de façon systématique (❓). Environ 21 img/s
  reçues par Hyperion avec le grabber retenu.

## Presets par zones (hors ambilight)

Action `esphome.govee_bandeaux_paint`, exemple de preset Home Assistant :

```yaml
alias: "Preset - Zones"
sequence:
  - action: esphome.govee_bandeaux_paint
    data: { strip: bas,  spec: "1-15:FF6000,16-45:6000FF" }
  - action: esphome.govee_bandeaux_paint
    data: { strip: haut, spec: "1-45:2000FF" }
  - action: light.turn_on
    target: { entity_id: [light.bandeaux_led_bande_haut, light.bandeaux_led_bande_bas] }
    data: { brightness_pct: 40 }
```

Utilisable seulement Ambilight éteint. Les plages exactes se lisent avec l'effet « Repères ».
