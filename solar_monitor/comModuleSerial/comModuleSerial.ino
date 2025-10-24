#include <SoftwareSerial.h>

SoftwareSerial comModuleSerial(19, 18); // RX on pin 19, TX on pin 18

void setup() {
  Serial.begin(9600);
  while (!Serial) {
    ; // Wait for serial port to connect (needed for native USB port only)
  }

  comModuleSerial.begin(9600);

  Serial.println("ComModule Serial Bridge Ready");
  Serial.println("Type messages to send to comModuleSerial");
  Serial.println("Received data from comModuleSerial will be displayed here");
  Serial.println("-------------------------------------------------");
}

void loop() {
  // Check if data is available from comModuleSerial and forward to Serial Monitor
  if (comModuleSerial.available()) {
    char received = comModuleSerial.read(); 
    Serial.print(received);
  }

  // Check if data is available from Serial Monitor and forward to comModuleSerial
  if (Serial.available()) {
    char toSend = Serial.read();
    Serial.print("From Serial input: ");
    Serial.println(toSend);
    comModuleSerial.write(toSend);
  }
}