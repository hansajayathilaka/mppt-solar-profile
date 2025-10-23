// High Frequency PWM for Arduino Mega - Pin 9 (OC1A)
// Frequency range: 244 Hz to 8 MHz

void setupPWM(uint32_t frequency_hz) {
  pinMode(9, OUTPUT);
  
  TCCR1A = 0;
  TCCR1B = 0;
  TCNT1 = 0;
  
  TCCR1A = (1 << COM1A1) | (1 << WGM11);
  TCCR1B = (1 << WGM13) | (1 << WGM12) | (1 << CS10);
  
  setFrequency(frequency_hz);
  setDutyCycle(50.0);
}

void setDutyCycle(float percentage) {
  if (percentage < 0) percentage = 0;
  if (percentage > 100) percentage = 100;
  OCR1A = (uint16_t)((percentage / 100.0) * ICR1);
}

void setFrequency(uint32_t frequency_hz) {
  uint32_t icr_value = (16000000UL / frequency_hz) - 1;
  if (icr_value < 1) icr_value = 1;
  if (icr_value > 65535) icr_value = 65535;
  
  float current_duty = ((float)OCR1A / (float)ICR1) * 100.0;
  ICR1 = icr_value;
  OCR1A = (uint16_t)((current_duty / 100.0) * ICR1);
}

uint32_t getCurrentFrequency() {
  return 16000000UL / (ICR1 + 1);
}

float getCurrentDutyCycle() {
  return ((float)OCR1A / (float)ICR1) * 100.0;
}

void setup() {
  Serial.begin(115200);
  
  setupPWM(25000);  // Set your frequency here
  
  Serial.println("PWM initialized on Pin 9");
  Serial.print("Frequency: ");
  Serial.print(getCurrentFrequency());
  Serial.println(" Hz");
}

void loop() {
  // Your code here
}
