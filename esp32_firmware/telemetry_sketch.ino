#include <WiFi.h>
#include <HTTPClient.h>
#include <mbedtls/md.h>

const char* ssid = "Your_WiFi_Name";
const char* password = "WiFi_password";

// Replace with your PC's IPv4 address running FastAPI
const char* serverName = "http://192.168.X.XX:8000/api/iot/verify";

const char* DEVICE_SECRET = "SUPER_SECRET_ESP32_KEY_123";
const char* DEVICE_ID = "ESP32_SECURE_NODE_01";

void setup() {
  Serial.begin(115200);
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nConnected to Wi-Fi!");
}

String generateHMAC(String payload, String secret) {
  byte hmacResult[32];
  mbedtls_md_context_t ctx;
  mbedtls_md_type_t md_type = MBEDTLS_MD_SHA256;

  mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(md_type), 1);
  mbedtls_md_hmac_starts(&ctx, (const unsigned char*)secret.c_str(), secret.length());
  mbedtls_md_hmac_update(&ctx, (const unsigned char*)payload.c_str(), payload.length());
  mbedtls_md_hmac_finish(&ctx, hmacResult);
  mbedtls_md_free(&ctx);

  String output = "";
  for (int i = 0; i < 32; i++) {
    char str[3];
    sprintf(str, "%02x", (int)hmacResult[i]);
    output += str;
  }
  return output;
}

void loop() {
  if (WiFi.status() == WL_CONNECTED) {
    long rssi = WiFi.RSSI(); 
    unsigned long timestamp = millis();

    // Must match Python string formatting: Device ID + RSSI + Timestamp
    String rawData = String(DEVICE_ID) + String(rssi) + String(timestamp);
    String signature = generateHMAC(rawData, String(DEVICE_SECRET));

    String jsonPayload = "{";
    jsonPayload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
    jsonPayload += "\"noise_level\":" + String(rssi) + ",";
    jsonPayload += "\"timestamp\":" + String(timestamp) + ",";
    jsonPayload += "\"signature\":\"" + signature + "\"";
    jsonPayload += "}";

    HTTPClient http;
    http.begin(serverName);
    http.addHeader("Content-Type", "application/json");

    int httpResponseCode = http.POST(jsonPayload);
    if (httpResponseCode > 0) {
      Serial.println("HTTP Response code: " + String(httpResponseCode));
      Serial.println(http.getString());
    } else {
      Serial.println("Error on sending POST: " + String(httpResponseCode));
    }
    http.end();
  }
  delay(5000);
}