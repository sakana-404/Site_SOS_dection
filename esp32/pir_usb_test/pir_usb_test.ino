constexpr int BUZZER_PIN = 16;
constexpr int PIR_PIN = 17;
constexpr unsigned long SERIAL_BAUD_RATE = 115200;

int previousPirState = LOW;

void setup() {
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(PIR_PIN, INPUT);

  Serial.begin(SERIAL_BAUD_RATE);
  previousPirState = digitalRead(PIR_PIN);
  Serial.println("PIR_USB_TEST_READY");
}

void loop() {
  const int pirState = digitalRead(PIR_PIN);
  digitalWrite(BUZZER_PIN, pirState == HIGH ? HIGH : LOW);

  if (pirState == HIGH && previousPirState == LOW) {
    Serial.println("PIR_USB_TEST_MOTION");
  }

  previousPirState = pirState;
  delay(20);
}
