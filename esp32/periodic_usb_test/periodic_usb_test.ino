#include <Arduino.h>

constexpr unsigned long SERIAL_BAUD_RATE = 115200;
constexpr unsigned long MESSAGE_INTERVAL_MS = 60000;

unsigned long lastMessageMs = 0;

void setup() {
  Serial.begin(SERIAL_BAUD_RATE);
  lastMessageMs = millis();
  Serial.println("ESP32_PERIODIC_TEST_READY");
}

void loop() {
  const unsigned long now = millis();
  if (now - lastMessageMs >= MESSAGE_INTERVAL_MS) {
    lastMessageMs = now;
    Serial.println("ESP32_PERIODIC_TEST");
  }

  delay(10);
}
