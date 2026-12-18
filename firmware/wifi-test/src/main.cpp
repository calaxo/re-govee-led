// wifi-test : pilote un bandeau Govee 24 V (IC 1 = 6 LED, ordre BRG, timings 312/688 ns) depuis
// le WiFi. Page web minimaliste pour le telephone + API HTTP + OTA.
//
// Cablage : GPIO16 -> DATA du bandeau (direct), GND ESP <-> GND bandeau. Le 24 V ne touche pas l'ESP.
// ⚠️ Debrancher la DATA du boitier Govee du bandeau (garder son 24 V / GND si c'est lui qui alimente).
//
// API (GET) :
//   /            page web
//   /status      etat JSON
//   /set?rgb=FF0000            tout le bandeau
//   /seg?n=3&rgb=00FF00        un pixel (1..N)
//   /segs?v=FF0000,00FF00,...  N couleurs d'un coup (une par pixel, les manquantes = noir)
//   /bright?v=0..255           luminosite globale (defaut 64 : ~equivalent Govee)
//   /pixels?n=15               nombre de pixels envoyes
//   /chase  /rainbow  /off     effets de test
//   /timing?t=govee|ws2812x|ws2811|800k|sk6812|ws2805|400k   changer les timings a chaud
//   /update  (POST multipart "firmware")  mise a jour OTA poussee depuis le PC (reseau IoT isole)
#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <ArduinoOTA.h>
#include <HTTPUpdateServer.h>
#include <NeoPixelBus.h>
#include "secrets.h"

#ifndef LED_PIN
#define LED_PIN 16
#endif
#ifndef DEFAULT_PIXELS
#define DEFAULT_PIXELS 15
#endif
static const uint16_t MAX_PIXELS = 300;

// --- timings releves sur le boitier Govee H618A (sniffer-data) ---------------------------------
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
typedef NeoEsp32RmtMethodBase<NeoEsp32RmtSpeedGovee, NeoEsp32RmtChannel0> GoveeMethod;

// --- bus interchangeable a chaud : permet de tester d'autres timings (ceux de WLED / ESPHome) en OTA
struct Bus {
  virtual ~Bus() {}
  virtual void begin() = 0;
  virtual void set(uint16_t i, RgbColor c) = 0;
  virtual void show() = 0;
  virtual const char* name() = 0;
};
template <class M> struct BusT : Bus {
  NeoPixelBus<NeoRgbFeature, M> b; const char* n;
  BusT(uint16_t np, uint8_t pin, const char* nm) : b(np, pin), n(nm) {}
  void begin() override { b.Begin(); }
  void set(uint16_t i, RgbColor c) override { b.SetPixelColor(i, c); }
  void show() override { b.Show(); }
  const char* name() override { return n; }
};
Bus* strip = nullptr;
String timingName = "govee";
Bus* makeBus(const String& t, uint16_t np) {
  if (t == "ws2812x") return new BusT<NeoEsp32Rmt0Ws2812xMethod>(np, LED_PIN, "ws2812x 0=400/850 1=800/450 (WLED WS281x)");
  if (t == "ws2811")  return new BusT<NeoEsp32Rmt0Ws2811Method>(np, LED_PIN, "ws2811 0=300/950 1=900/350");
  if (t == "800k")    return new BusT<NeoEsp32Rmt0800KbpsMethod>(np, LED_PIN, "800kbps 0=400/850 1=800/450 reset 50us");
  if (t == "sk6812")  return new BusT<NeoEsp32Rmt0Sk6812Method>(np, LED_PIN, "sk6812 0=400/850 1=800/450 reset 80us");
  if (t == "ws2805")  return new BusT<NeoEsp32Rmt0Ws2805Method>(np, LED_PIN, "ws2805 0=300/790 1=790/300");
  if (t == "400k")    return new BusT<NeoEsp32Rmt0400KbpsMethod>(np, LED_PIN, "400kbps");
  return new BusT<GoveeMethod>(np, LED_PIN, "govee 0=312/938 1=688/562");
}
uint16_t nPixels = DEFAULT_PIXELS;
uint8_t brightness = 64;                 // 64/255 ~ le plafond Govee (0x42) : meme rendu qu'avant
RgbColor frame[MAX_PIXELS];              // couleurs voulues (avant luminosite / ordre)
enum Mode { STATIC, CHASE, RAINBOW } mode = STATIC;
WebServer server(80);
HTTPUpdateServer httpUpdater;   // OTA pousse par HTTP : curl -F "firmware=@firmware.bin" http://IP/update

void makeStrip() {
  if (strip) { delete strip; strip = nullptr; delay(5); }
  strip = makeBus(timingName, nPixels);
  strip->begin();
}

// BRG : octet0 = B, octet1 = R, octet2 = G
inline RgbColor toWire(const RgbColor& c) {
  return RgbColor((uint8_t)((uint16_t)c.B * brightness / 255), (uint8_t)((uint16_t)c.R * brightness / 255), (uint8_t)((uint16_t)c.G * brightness / 255));
}
void show() {
  for (uint16_t i = 0; i < nPixels; i++) strip->set(i, toWire(frame[i]));
  strip->show();
}
void fillAll(RgbColor c) { for (uint16_t i = 0; i < MAX_PIXELS; i++) frame[i] = c; }

bool parseHex(const String& s, RgbColor& out) {
  if (s.length() != 6) return false;
  uint32_t v = strtoul(s.c_str(), nullptr, 16);
  out = RgbColor((v >> 16) & 255, (v >> 8) & 255, v & 255);
  return true;
}
String statusJson() {
  String j = "{\"pixels\":" + String(nPixels) + ",\"brightness\":" + String(brightness) + ",\"mode\":\"" +
             (mode == STATIC ? "static" : mode == CHASE ? "chase" : "rainbow") + "\",\"ip\":\"" + WiFi.localIP().toString() +
             "\",\"rssi\":" + String(WiFi.RSSI()) + ",\"timing\":\"" + strip->name() + "\",\"px\":[";
  for (uint16_t i = 0; i < nPixels; i++) { char b[8]; snprintf(b, sizeof b, "%02X%02X%02X", frame[i].R, frame[i].G, frame[i].B); j += String("\"") + b + "\"" + (i + 1 < nPixels ? "," : ""); }
  return j + "]}";
}

const char PAGE[] PROGMEM = R"HTML(<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>Govee test</title><style>body{font-family:sans-serif;background:#111;color:#eee;margin:16px}button{font-size:18px;padding:12px;margin:4px;border:0;border-radius:8px}
.c{display:flex;flex-wrap:wrap}#px button{width:52px;height:40px;color:#000;font-size:12px}input[type=range]{width:90%}</style>
<h2>Govee 24V — test ESP32</h2>
<div class=c>
<button style="background:#f00" onclick="g('/set?rgb=FF0000')">Rouge</button><button style="background:#0f0" onclick="g('/set?rgb=00FF00')">Vert</button>
<button style="background:#00f;color:#fff" onclick="g('/set?rgb=0000FF')">Bleu</button><button style="background:#fff" onclick="g('/set?rgb=FFFFFF')">Blanc</button>
<button style="background:#333;color:#fff" onclick="g('/off')">OFF</button></div>
<div class=c><button onclick="g('/chase')">Chenillard</button><button onclick="g('/rainbow')">Arc-en-ciel</button></div>
<p>Luminosité <span id=bv></span><br><input type=range min=1 max=255 id=b oninput="bv.textContent=this.value" onchange="g('/bright?v='+this.value)"></p>
<p>Pixels <input id=n size=4> <button onclick="g('/pixels?n='+n.value)">OK</button></p>
<p>Un pixel : <input type=color id=col value="#ff8000"> puis clic sur un numéro</p><div id=px class=c></div>
<pre id=st></pre>
<script>
async function g(u){await fetch(u);st.textContent=await (await fetch('/status')).text();}
async function init(){const s=await (await fetch('/status')).json();b.value=s.brightness;bv.textContent=s.brightness;n.value=s.pixels;
px.innerHTML='';for(let i=1;i<=s.pixels;i++){const x=document.createElement('button');x.textContent=i;x.style.background='#'+s.px[i-1];x.onclick=()=>g('/seg?n='+i+'&rgb='+col.value.slice(1).toUpperCase());px.appendChild(x);}
st.textContent=JSON.stringify(s);}init();setInterval(init,4000);
</script>)HTML";

void setup() {
  Serial.begin(115200);
  delay(200);
  fillAll(RgbColor(0));
  makeStrip();
  show();

  IPAddress ip, gw, mask, dns;
  ip.fromString(STA_IP); gw.fromString(STA_GW); mask.fromString(STA_MASK); dns.fromString(STA_DNS);
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("govee-test");
  WiFi.config(ip, gw, mask, dns);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  Serial.print("WiFi");
  uint32_t t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) { delay(250); Serial.print("."); }
  Serial.printf("\nIP : %s (RSSI %d)\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  MDNS.begin("govee-test");
  ArduinoOTA.setHostname("govee-test");
  ArduinoOTA.begin();

  server.on("/", []() { server.send_P(200, "text/html", PAGE); });
  server.on("/status", []() { server.send(200, "application/json", statusJson()); });
  server.on("/set", []() { RgbColor c; if (!parseHex(server.arg("rgb"), c)) { server.send(400, "text/plain", "rgb=RRGGBB"); return; } mode = STATIC; fillAll(c); show(); server.send(200, "text/plain", "ok"); });
  server.on("/off", []() { mode = STATIC; fillAll(RgbColor(0)); show(); server.send(200, "text/plain", "ok"); });
  server.on("/seg", []() { RgbColor c; int n = server.arg("n").toInt(); if (n < 1 || n > nPixels || !parseHex(server.arg("rgb"), c)) { server.send(400, "text/plain", "n=1..N&rgb=RRGGBB"); return; } mode = STATIC; frame[n-1] = c; show(); server.send(200, "text/plain", "ok"); });
  server.on("/segs", []() { String v = server.arg("v"); mode = STATIC; fillAll(RgbColor(0)); int i = 0, from = 0; while (from <= (int)v.length() && i < nPixels) { int to = v.indexOf(',', from); if (to < 0) to = v.length(); RgbColor c; if (parseHex(v.substring(from, to), c)) frame[i] = c; i++; from = to + 1; } show(); server.send(200, "text/plain", "ok"); });
  server.on("/bright", []() { int v = server.arg("v").toInt(); if (v < 1 || v > 255) { server.send(400, "text/plain", "v=1..255"); return; } brightness = v; show(); server.send(200, "text/plain", "ok"); });
  server.on("/pixels", []() { int n = server.arg("n").toInt(); if (n < 1 || n > MAX_PIXELS) { server.send(400, "text/plain", "n=1..300"); return; } nPixels = n; makeStrip(); show(); server.send(200, "text/plain", "ok"); });
  server.on("/timing", []() { String t = server.arg("t"); if (!t.length()) { server.send(400, "text/plain", "t=govee|ws2812x|ws2811|800k|sk6812|ws2805|400k"); return; } timingName = t; makeStrip(); show(); server.send(200, "text/plain", String("ok ") + strip->name()); });
  server.on("/chase", []() { mode = CHASE; server.send(200, "text/plain", "ok"); });
  server.on("/rainbow", []() { mode = RAINBOW; server.send(200, "text/plain", "ok"); });
  httpUpdater.setup(&server, "/update");
  server.onNotFound([]() { server.send(404, "text/plain", "?"); });
  server.begin();
  Serial.println("HTTP pret : http://govee-test.local/  ou  http://" + WiFi.localIP().toString() + "/");
}

void loop() {
  server.handleClient();
  ArduinoOTA.handle();
  static uint32_t last = 0, pos = 0;
  uint32_t now = millis();
  if (mode == CHASE && now - last > 300) {
    last = now; fillAll(RgbColor(0)); frame[pos % nPixels] = RgbColor(255, 0, 0); pos++; show();
  } else if (mode == RAINBOW && now - last > 40) {
    last = now; pos++;
    for (uint16_t i = 0; i < nPixels; i++) frame[i] = HslColor((float)((i * 17 + pos) % 256) / 255.0f, 1.0f, 0.5f);
    show();
  } else if (mode == STATIC && now - last > 50) {   // rafraichissement continu comme le boitier Govee
    last = now; show();
  }
}
