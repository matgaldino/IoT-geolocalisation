#include <Arduino.h>
#include <HardwareSerial.h>
#include <WiFi.h>

// ---------- PINS & PERIPHERALS ----------
#define LED_PIN 2

// LoRa-E5 <-> ESP32 UART2
#define LORA_RX_GPIO 16     // LoRa TX -> ESP32 RX2
#define LORA_TX_GPIO 17     // LoRa RX -> ESP32 TX2
HardwareSerial LoRa(2);     // UART2

// ---------- LORAWAN CREDENTIALS ----------
const char* DEV_EUI = "70B3D57ED0073221";
const char* APP_EUI = "0000000000000000";
const char* APP_KEY = "6143169A89547074C3E84B12FDE1AC4B";

// ---------- LORAWAN CONFIG ----------
const char* REGION   = "EU868";
const char* DATARATE = "DR3";

// ---------- TIMING ----------
static const uint32_t UPLINK_PERIOD_MS = 15000;

// ======================================================
// DOWNLINK PARSER (unchanged)
// ======================================================
String byteToHex(uint8_t b) {
  const char* hex = "0123456789ABCDEF";
  String s;
  s += hex[(b >> 4) & 0x0F];
  s += hex[b & 0x0F];
  return s;
}

void setLed(bool on) {
  digitalWrite(LED_PIN, on ? HIGH : LOW);
}

bool parseDownlinkAndAct(const String& resp) {
  int rxPos = resp.indexOf("RX:");
  if (rxPos < 0) return false;

  String tail = resp.substring(rxPos);
  tail.replace("\"", "");

  int colon = tail.indexOf(':');
  if (colon < 0 || colon + 3 > tail.length()) return false;

  int i = colon + 1;
  while (i < (int)tail.length() && isspace((unsigned char)tail[i])) i++;
  if (i + 1 >= (int)tail.length()) return false;

  auto hexVal = [](char c)->int {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
  };

  int hi = hexVal(tail[i]);
  int lo = hexVal(tail[i + 1]);
  if (hi < 0 || lo < 0) return false;

  uint8_t byteVal = (hi << 4) | lo;

  if (byteVal == 0x01) {
    Serial.println("Downlink: LED ON");
    setLed(true);
  } else if (byteVal == 0x00) {
    Serial.println("Downlink: LED OFF");
    setLed(false);
  } else {
    Serial.print("Downlink (ignored): 0x");
    Serial.println(byteToHex(byteVal));
  }
  return true;
}

// ======================================================
// LORA MODULE CLASS (full version)
// ======================================================
class LoRaModule {
  private:
    HardwareSerial& serial;
    String dev_eui, app_eui, app_key, region, data_rate;
    int max_attempts;

    String readResponse(uint32_t timeout_ms) {
      String resp = "";
      uint32_t start = millis();
      while (millis() - start < timeout_ms) {
        while (serial.available()) {
          char c = (char)serial.read();
          resp += c;
          start = millis();
        }
        delay(2);
      }
      return resp;
    }

    String sendAT(const String& cmd, uint32_t wait_ms) {
      serial.print(cmd);
      serial.print("\r\n");
      delay(10);
      String resp = readResponse(wait_ms);
      Serial.print(">> "); Serial.println(cmd);
      Serial.print("<< "); Serial.println(resp);
      return resp;
    }

    bool contains(const String& hay, const String& needle) {
      return hay.indexOf(needle) >= 0;
    }

  public:
    LoRaModule(HardwareSerial& ser,
               String dev_eui, String app_eui, String app_key,
               String region, String data_rate,
               int max_attempts = 3)
      : serial(ser), dev_eui(dev_eui), app_eui(app_eui), app_key(app_key),
        region(region), data_rate(data_rate), max_attempts(max_attempts) {}

    void beginUART(int baud, int rx_pin, int tx_pin) {
      serial.begin(baud, SERIAL_8N1, rx_pin, tx_pin);
      delay(200);
    }

    void setupLoRaModule() {
      sendAT("AT", 3000);
      sendAT("AT+RESET", 3000);
      delay(500);

      sendAT("AT+MODE=LWOTAA", 3000);
      sendAT("AT+DR=" + region, 3000);

      sendAT("AT+ID=DevEui,\"" + dev_eui + "\"", 3000);
      sendAT("AT+ID=AppEui,\"" + app_eui + "\"", 3000);
      sendAT("AT+KEY=APPKEY,\"" + app_key + "\"", 3000);

      sendAT("AT+DR=" + data_rate, 3000);
      sendAT("AT+CLASS=A", 3000);
      sendAT("AT+PORT=1", 3000);

      sendAT("AT+ID", 3000);
    }

    bool joinNetwork() {
      for (int attempt = 1; attempt <= max_attempts; attempt++) {
        Serial.printf("Trying JOIN (%d/%d)...\n", attempt, max_attempts);
        String resp = sendAT("AT+JOIN", 20000);

        if (contains(resp, "+JOIN: Network joined") || contains(resp, "+JOIN: Joined already")) {
          Serial.println("JOIN succeeded!");
          return true;
        }
        Serial.println("JOIN failed. Trying again...");
        delay(3000);
      }
      Serial.println("JOIN failed after all attempts.");
      return false;
    }

    bool sendHex(const String& hexPayload) {
      String resp = sendAT("AT+MSGHEX=" + hexPayload, 6000);

      parseDownlinkAndAct(resp);

      if (contains(resp, "Done")) {
        Serial.println("Uplink OK.");
        return true;
      }

      Serial.println("Uplink possibly failed.");
      return false;
    }
};

LoRaModule lora(LoRa, DEV_EUI, APP_EUI, APP_KEY, REGION, DATARATE, 5);

// ======================================================
// WIFI SCAN HELPERS
// ======================================================
String macToHex(const uint8_t* mac) {
  String hex = "";
  for (int i = 0; i < 6; i++) hex += byteToHex(mac[i]);
  return hex;
}

uint8_t rssiToUnsigned(int rssi) {
  int val = 256 + rssi;
  if (val < 0) val = 0;
  if (val > 255) val = 255;
  return (uint8_t)val;
}

// ======================================================
// Detecta se o MAC é local (bit U/L = 1 → hotspot / celular)
// ======================================================
bool isLocalMAC(const uint8_t* mac) {
  return (mac[0] & 0x02) != 0;
}

// ======================================================
// BUILD PAYLOAD: 5 strongest APs (MAC 6 bytes + RSSI 1 byte)
// + DEBUG: SSID + MAC + RSSI
// + FILTRO: Ignorar MAC local / hotspot
// ======================================================
String buildWiFiPayloadHEX() {
  int n = WiFi.scanNetworks();
  if (n <= 0) {
    Serial.println("WiFi Scan: No networks.");
    return "";
  }

  // Criar vetor auxiliar (indice + RSSI)
  struct APInfo {
    int index;
    int rssi;
  };

  APInfo aps[n];

  for (int i = 0; i < n; i++) {
    aps[i].index = i;
    aps[i].rssi = WiFi.RSSI(i);
  }

  // Ordenação por RSSI (maior primeiro)
  for (int i = 0; i < n - 1; i++) {
    for (int j = i + 1; j < n; j++) {
      if (aps[j].rssi > aps[i].rssi) {
        APInfo temp = aps[i];
        aps[i] = aps[j];
        aps[j] = temp;
      }
    }
  }

  Serial.printf("\n=== SCAN COMPLETO: %d redes detectadas ===\n", n);

  String hex = "";
  int added = 0;

  for (int k = 0; k < n && added < 5; k++) {
    int idx = aps[k].index;

    uint8_t mac[6];
    WiFi.BSSID(idx, mac);
    String ssid = WiFi.SSID(idx);

    // ======================================================
    // FILTRO: Ignorar MAC local (hotspot)
    // ======================================================
    if (isLocalMAC(mac)) {
      Serial.printf("IGNORANDO HOTSPOT: SSID=\"%s\"  MAC=%s (U/L bit = 1)\n",
                    ssid.c_str(),
                    macToHex(mac).c_str());
      continue;
    }

    // Converter RSSI
    uint8_t rssiByte = rssiToUnsigned(aps[k].rssi);

    // PRINT DEBUG
    Serial.printf(
      "#%d  SSID=\"%s\"  MAC=%s  RSSI=%d  EncRSSI=%02X\n",
      added + 1,
      ssid.c_str(),
      macToHex(mac).c_str(),
      aps[k].rssi,
      rssiByte
    );

    // Montar payload LoRa
    hex += macToHex(mac);
    hex += byteToHex(rssiByte);

    added++;
  }

  if (added == 0) {
    Serial.println("\n⚠ Nenhuma rede válida após filtros (todas eram hotspots).");
    return "";
  }

  Serial.println("=============================\n");

  return hex;
}

// ======================================================
// SETUP
// ======================================================
void setup() {
  Serial.begin(115200);
  delay(200);

  Serial.println("\n[ESP32 + LoRa-E5 | WiFi Location Sender]");

  pinMode(LED_PIN, OUTPUT);
  setLed(false);

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  lora.beginUART(9600, LORA_RX_GPIO, LORA_TX_GPIO);
  lora.setupLoRaModule();

  if (!lora.joinNetwork())
    Serial.println("JOIN failed.");
}

uint32_t lastUplink = 0;

// ======================================================
// LOOP
// ======================================================
void loop() {
  if (millis() - lastUplink >= UPLINK_PERIOD_MS) {
    lastUplink = millis();

    Serial.println("Scanning WiFi...");
    String hexPayload = buildWiFiPayloadHEX();

    if (hexPayload.length() == 0) {
      Serial.println("Nothing to send.");
      return;
    }

    Serial.print("Payload HEX: ");
    Serial.println(hexPayload);

    lora.sendHex(hexPayload);
  }

  delay(10);
}
