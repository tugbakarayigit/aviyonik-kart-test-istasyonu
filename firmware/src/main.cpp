#include <Arduino.h>

const int LED_PIN = 2;

void setup() {
  Serial.begin(115200);
  pinMode(LED_PIN, OUTPUT);
  Serial.println("IMU-01 firmware: ilk test");
}

void loop() {
  digitalWrite(LED_PIN, HIGH);
  Serial.println("LED yandi");
  delay(500);
  digitalWrite(LED_PIN, LOW);
  Serial.println("LED sondu");
  delay(500);
}
