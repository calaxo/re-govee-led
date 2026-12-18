// Test de recette : ESP32 -> chute de bandeau Govee 24 V (WS2811-class, 1 IC = 6 LED).
//
// Câblage (voir README.md du dossier) :
//   ESP GND      <-> GND du bandeau (masse commune OBLIGATOIRE)
//   ESP GPIO 16  --> résistance 330 Ω --> DATA du bandeau (DIN, côté début de la chute)
//   24 V du bandeau : alim de labo réglée à 24 V (ou l'alim Govee), JAMAIS sur l'ESP.
//   ESP alimenté par l'USB du PC.
//
// Séquence au boot : pixel 0 rouge 2 s, vert 2 s, bleu 2 s, blanc 2 s, puis chenillard rouge.
// Clavier du moniteur série (115200) :
//   r g b w k  : tout le bandeau rouge / vert / bleu / blanc / noir
//   c          : chenillard (un pixel rouge qui avance)
//   1..6       : ordre des couleurs RGB RBG GRB GBR BRG BGR (par défaut 1 = RGB)
//   + -        : luminosité
//   n          : pixel 0 seul en blanc (pour compter combien de LED = 1 pixel)
#include <Arduino.h>
#include <NeoPixelBus.h>

#ifndef LED_PIN
#define LED_PIN 16
#endif
#ifndef NUM_PIXELS
#define NUM_PIXELS 8
#endif

// Timings releves sur le boitier Govee H618A (sniffer-data, 2026-09-10) :
// 800 kbit/s, Tbit 1250 ns, T0H ~312 ns, T1H ~688 ns, trame de 15 px x 24 bits toutes les 19,5 ms.
class NeoEsp32RmtSpeedGovee : public NeoEsp32RmtSpeedBase {
public:
  const static DRAM_ATTR uint32_t RmtBit0 = Item32Val(312, 938);
  const static DRAM_ATTR uint32_t RmtBit1 = Item32Val(688, 562);
  const static DRAM_ATTR uint16_t RmtDurationReset = FromNs(300000);
  static void IRAM_ATTR Translate(const void* src, rmt_item32_t* dest, size_t src_size, size_t wanted_num,
                                  size_t* translated_size, size_t* item_num);
};
void IRAM_ATTR NeoEsp32RmtSpeedGovee::Translate(const void* src, rmt_item32_t* dest, size_t src_size, size_t wanted_num,
                                                size_t* translated_size, size_t* item_num) {
  _translate(src, dest, src_size, wanted_num, translated_size, item_num, RmtBit0, RmtBit1, RmtDurationReset);
}
typedef NeoEsp32RmtMethodBase<NeoEsp32RmtSpeedGovee, NeoEsp32RmtChannel0> NeoEsp32Rmt0GoveeMethod;

#if defined(SPEED_GOVEE)
typedef NeoEsp32Rmt0GoveeMethod Method;
static const char* SPEED_NAME = "800 kbps GOVEE (312/688 ns)";
#elif defined(SPEED_400K)
typedef NeoEsp32Rmt0400KbpsMethod Method;
static const char* SPEED_NAME = "400 kbps";
#elif defined(SPEED_WS2812X)
typedef NeoEsp32Rmt0Ws2812xMethod Method;   // 800 kbps, 1 = 800/450 ns, 0 = 400/850 ns
static const char* SPEED_NAME = "800 kbps (WS2812x 800/450)";
#elif defined(INVERTED)
typedef NeoEsp32Rmt0Ws2811InvertedMethod Method;   // 800 kbps WS2811, sortie inversee (via transistor)
static const char* SPEED_NAME = "800 kbps (WS2811) INVERSE";
#else
typedef NeoEsp32Rmt0Ws2811Method Method;   // 800 kbps, timings WS2811
static const char* SPEED_NAME = "800 kbps (WS2811)";
#endif

// On envoie toujours 3 octets par pixel ; la permutation des couleurs est faite ici, à la main.
NeoPixelBus<NeoRgbFeature, Method> strip(NUM_PIXELS, LED_PIN);

static const char* ORDER_NAMES[6] = {"RGB", "RBG", "GRB", "GBR", "BRG", "BGR"};
static const uint8_t ORDER_IDX[6][3] = {{0,1,2},{0,2,1},{1,0,2},{1,2,0},{2,0,1},{2,1,0}};
#ifdef SPEED_GOVEE
uint8_t order = 4;          // BRG : releve sur le boitier Govee H618A
#else
uint8_t order = 0;          // index dans ORDER_*
#endif
uint8_t brightness = 64;    // 0..255
enum Mode { CHASE, SOLID, SINGLE } mode = CHASE;
RgbColor solidColor(255, 0, 0);
uint16_t chasePos = 0;
uint32_t lastStep = 0;

RgbColor mapOrder(RgbColor c) {
  uint8_t in[3] = {c.R, c.G, c.B};
  uint8_t out[3];
  // La position k du flux reçoit la composante ORDER_IDX[order][k] de la couleur voulue.
  for (int k = 0; k < 3; k++) out[k] = (uint8_t)((uint16_t)in[ORDER_IDX[order][k]] * brightness / 255);
  return RgbColor(out[0], out[1], out[2]);
}

void fill(RgbColor c) {
  for (uint16_t i = 0; i < NUM_PIXELS; i++) strip.SetPixelColor(i, mapOrder(c));
  strip.Show();
}

void single(uint16_t idx, RgbColor c) {
  for (uint16_t i = 0; i < NUM_PIXELS; i++) strip.SetPixelColor(i, RgbColor(0));
  strip.SetPixelColor(idx, mapOrder(c));
  strip.Show();
}

void status() {
  Serial.printf("[pin %d | %d pixels | %s | ordre %s | lum %d]\n", LED_PIN, NUM_PIXELS, SPEED_NAME, ORDER_NAMES[order], brightness);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  strip.Begin();
  strip.Show();
  Serial.println("\n=== test-chenillard Govee 24V ===");
  status();
  // Etat connu au boot (un reset par ouverture du port serie est normal sur un devkit) :
  // tout le bandeau en ROUGE fixe. La sequence R/V/B/Blanc se lance avec la touche 's'.
  mode = SOLID; solidColor = RgbColor(255,0,0); fill(solidColor);
  Serial.println("tout ROUGE. Touches : r g b w k (couleur) c (chenillard) s (sequence) 1-6 (ordre) + - n");
}

void sequence() {
  const struct { const char* n; RgbColor c; } seq[] = {
    {"ROUGE", RgbColor(255,0,0)}, {"VERT", RgbColor(0,255,0)}, {"BLEU", RgbColor(0,0,255)}, {"BLANC", RgbColor(255,255,255)} };
  for (auto& s : seq) {
    Serial.printf("pixel 0 -> %s (si tu vois une autre couleur, note-la : ca donne l'ordre)\n", s.n);
    single(0, s.c);
    delay(3000);
  }
}

void loop() {
  if (Serial.available()) {
    char ch = Serial.read();
    switch (ch) {
      case 'r': mode = SOLID; solidColor = RgbColor(255,0,0); break;
      case 'g': mode = SOLID; solidColor = RgbColor(0,255,0); break;
      case 'b': mode = SOLID; solidColor = RgbColor(0,0,255); break;
      case 'w': mode = SOLID; solidColor = RgbColor(255,255,255); break;
      case 'k': mode = SOLID; solidColor = RgbColor(0,0,0); break;
      case 'c': mode = CHASE; break;
      case 'n': mode = SINGLE; break;
      case 's': sequence(); return;
      case '+': brightness = min(255, brightness + 32); break;
      case '-': brightness = max(8, brightness - 32); break;
      default:
        if (ch >= '1' && ch <= '6') order = ch - '1';
        else return;
    }
    status();
    if (mode == SOLID) fill(solidColor);
    if (mode == SINGLE) single(0, RgbColor(255,255,255));
  }
  if (mode == CHASE && millis() - lastStep > 400) {
    lastStep = millis();
    single(chasePos, RgbColor(255,0,0));
    chasePos = (chasePos + 1) % NUM_PIXELS;
  }
  // Rafraîchir en continu (comme le boîtier Govee, toutes les 20 ms) : si un IC reboote
  // (chute de tension), il reprend la bonne couleur au lieu de rester sur son état par défaut.
  static uint32_t lastRefresh = 0;
  if (mode != CHASE && millis() - lastRefresh > 50) {
    lastRefresh = millis();
    if (mode == SOLID) fill(solidColor); else single(0, RgbColor(255,255,255));
  }
}
