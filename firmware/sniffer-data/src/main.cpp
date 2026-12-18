// Sniffer de ligne DATA WS281x-like avec un ESP32 : echantillonnage GPIO en boucle serree
// (interruptions coupees), horodatage des fronts au cycle CPU (240 MHz -> ~4 ns), puis analyse :
//   - decoupage en trames (silence bas > RESET_US)
//   - largeur des impulsions hautes -> seuil 0/1 -> bits -> octets
//   - periode du bit, T0H / T1H medians, nb de bits par trame, hypothese 24 ou 32 bits/pixel
//   - premiers/derniers octets en hexa, periode entre trames, plus long silence
// Touches serie : c = capturer maintenant, a = capture auto toutes les 3 s (defaut), s = stop auto.
#include <Arduino.h>
#include <soc/gpio_struct.h>

#ifndef SNIFF_PIN
#define SNIFF_PIN 17
#endif
static const uint32_t MAX_EDGES = 8000;      // 4000 bits = ~166 px x 24 bits (limite DRAM)
static const uint32_t CAPTURE_US = 45000;    // fenetre 45 ms (>= 2 trames a 20 ms)
static const float    RESET_US = 40.0f;      // silence bas > 40 us = fin de trame

static uint32_t edges[MAX_EDGES];            // ccount du front
static uint8_t  levels[MAX_EDGES];           // niveau APRES le front
static uint32_t nEdges = 0;
static bool autoCapture = true;
static uint32_t cpuMHz = 240;

static inline uint32_t IRAM_ATTR ccount() { uint32_t c; asm volatile("rsr %0, ccount" : "=a"(c)); return c; }

void IRAM_ATTR capture() {
  const uint32_t mask = 1u << SNIFF_PIN;     // SNIFF_PIN < 32 obligatoire (registre GPIO.in)
  nEdges = 0;
  portDISABLE_INTERRUPTS();
  uint32_t last = (GPIO.in & mask) ? 1 : 0;
  uint32_t t0 = ccount();
  uint32_t limit = CAPTURE_US * cpuMHz;
  while (nEdges < MAX_EDGES) {
    uint32_t now = ccount();
    if ((uint32_t)(now - t0) > limit) break;
    uint32_t lvl = (GPIO.in & mask) ? 1 : 0;
    if (lvl != last) { edges[nEdges] = now; levels[nEdges] = (uint8_t)lvl; nEdges++; last = lvl; }
  }
  portENABLE_INTERRUPTS();
}

// tri + mediane (tableaux de quelques milliers de valeurs)
static void isort(uint32_t* v, uint32_t n) {
  for (uint32_t i = 1; i < n; i++) { uint32_t k = v[i]; int32_t j = (int32_t)i - 1; while (j >= 0 && v[j] > k) { v[j+1] = v[j]; j--; } v[j+1] = k; }
}
static uint32_t median(uint32_t* v, uint32_t n) { if (!n) return 0; isort(v, n); return v[n / 2]; }

static uint32_t highW[MAX_EDGES / 2];
static uint8_t  bits[MAX_EDGES / 2];
static uint32_t tmp0[MAX_EDGES / 2], tmp1[MAX_EDGES / 2];
static uint32_t frameStartPulse[64], frameStartTick[64];

void analyze() {
  const float ns = 1000.0f / cpuMHz;
  if (nEdges < 50) { Serial.printf("capture : %lu fronts -> rien sur la ligne (masse ? pin ? boitier eteint ?)\n", (unsigned long)nEdges); return; }
  Serial.printf("\n===== capture : %lu fronts sur %lu us%s =====\n", (unsigned long)nEdges, (unsigned long)CAPTURE_US, nEdges >= MAX_EDGES ? " (BUFFER PLEIN)" : "");

  // 1) impulsions hautes + decoupage en trames
  uint32_t nPulses = 0, frameCount = 0; bool inFrame = false;
  for (uint32_t i = 0; i + 1 < nEdges; i++) {
    if (levels[i] != 1) continue;                  // front montant -> impulsion haute jusqu'a edges[i+1]
    if ((edges[i+1] - edges[i]) * ns < 120.0f) continue;   // glitch < 120 ns : ignore
    if (!inFrame && frameCount < 64) { frameStartPulse[frameCount] = nPulses; frameStartTick[frameCount] = edges[i]; frameCount++; inFrame = true; }
    highW[nPulses++] = edges[i+1] - edges[i];
    if (i + 2 < nEdges) { uint32_t lo = edges[i+2] - edges[i+1]; if (lo * ns > RESET_US * 1000.0f) inFrame = false; }
  }
  uint32_t fullFrames = (frameCount >= 2) ? frameCount - 1 : 0;   // la derniere est peut-etre tronquee
  Serial.printf("impulsions : %lu | trames : %lu (dont %lu completes)\n", (unsigned long)nPulses, (unsigned long)frameCount, (unsigned long)fullFrames);

  // 2) seuil 0/1 au milieu entre min et max des largeurs hautes
  uint32_t mn = 0xFFFFFFFF, mx = 0;
  for (uint32_t k = 0; k < nPulses; k++) { if (highW[k] < mn) mn = highW[k]; if (highW[k] > mx) mx = highW[k]; }
  uint32_t thr = (uint32_t)(500.0f / ns), n0 = 0, n1 = 0;   // seuil absolu : haut > 500 ns = bit 1
  for (uint32_t k = 0; k < nPulses; k++) { bits[k] = highW[k] > thr; if (bits[k]) tmp1[n1++] = highW[k]; else tmp0[n0++] = highW[k]; }
  uint32_t t0h = median(tmp0, n0), t1h = median(tmp1, n1);
  // periode du bit = distance entre fronts montants consecutifs (< 5 us)
  uint32_t np = 0;
  for (uint32_t i = 0; i + 2 < nEdges; i++) if (levels[i] == 1 && levels[i+2] == 1) { uint32_t p = edges[i+2] - edges[i]; if (p * ns < 5000) tmp0[np++] = p; }
  uint32_t tbit = median(tmp0, np);
  Serial.printf("T0H ~ %.0f ns (x%lu) | T1H ~ %.0f ns (x%lu) | Tbit ~ %.0f ns -> %.0f kbit/s | min/max haut %.0f/%.0f ns\n",
                t0h * ns, (unsigned long)n0, t1h * ns, (unsigned long)n1, tbit * ns, tbit ? 1e6f / (tbit * ns) : 0.f, mn * ns, mx * ns);

  // 3) chaque trame complete : nb de bits, octets (debut ... fin)
  for (uint32_t f = 0; f < fullFrames; f++) {
    uint32_t a = frameStartPulse[f], b = frameStartPulse[f+1], nb = b - a;
    Serial.printf("--- trame %lu : %lu bits", (unsigned long)f, (unsigned long)nb);
    if (nb % 24 == 0) Serial.printf(" = %lu px x 24", (unsigned long)(nb / 24));
    if (nb % 32 == 0) Serial.printf(" (ou %lu px x 32)", (unsigned long)(nb / 32));
    Serial.print("\n    octets : ");
    uint32_t nBytes = nb / 8;
    for (uint32_t y = 0; y < nBytes; y++) {
      if (nBytes > 96 && y >= 48 && y + 24 < nBytes) { if (y == 48) Serial.print("... "); continue; }
      uint8_t v = 0; for (int q = 0; q < 8; q++) v = (v << 1) | bits[a + y*8 + q];
      Serial.printf("%02X%s", v, (y % 3 == 2) ? " | " : " ");
    }
    if (nb % 8) Serial.printf(" (+%lu bits)", (unsigned long)(nb % 8));
    Serial.println();
  }
  // 4) periode entre trames + plus long silence bas
  if (frameCount >= 2) { float per = (frameStartTick[1] - frameStartTick[0]) * ns / 1e6f; Serial.printf("periode entre trames ~ %.2f ms (%.1f img/s)\n", per, 1000.0f / per); }
  uint32_t maxLo = 0;
  for (uint32_t i = 0; i + 1 < nEdges; i++) if (levels[i] == 0) { uint32_t lo = edges[i+1] - edges[i]; if (lo > maxLo) maxLo = lo; }
  Serial.printf("plus long silence bas : %.0f us\n", maxLo * ns / 1000.0f);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  pinMode(SNIFF_PIN, INPUT);
  cpuMHz = getCpuFrequencyMhz();
  Serial.printf("\n=== sniffer DATA sur GPIO %d, CPU %lu MHz, fenetre %lu us ===\n", SNIFF_PIN, (unsigned long)cpuMHz, (unsigned long)CAPTURE_US);
  Serial.println("c = capture, a = auto 3 s, s = stop");
}

void loop() {
  static uint32_t lastAuto = 0;
  if (Serial.available()) {
    char ch = Serial.read();
    if (ch == 'c') { capture(); analyze(); }
    else if (ch == 'a') autoCapture = true;
    else if (ch == 's') autoCapture = false;
  }
  if (autoCapture && millis() - lastAuto > 3000) { lastAuto = millis(); capture(); analyze(); }
}
