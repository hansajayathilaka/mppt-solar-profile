/*
 * Solar Panel MPPT Power Monitoring System
 * Uses P&O Algorithm with DC-DC Boost Converter
 * Simple implementation with proper logging
 */

#include <Wire.h>
#include <INA226_WE.h>

// Hardware Configuration
#define I2C_ADDRESS 0x40
#define PWM_PIN 9
#define PWM_FREQUENCY 25000  // 25kHz for boost converter

// MPPT Parameters
float duty_cycle = 50.0;     // Starting duty cycle (%)
float delta = 2.0;           // Step size for P&O algorithm
float min_duty = 20.0;       // Minimum duty cycle
float max_duty = 75.0;       // Maximum duty cycle
float min_power = 0.1;       // Minimum power

// Power tracking variables
float current_power = 0;
float previous_power = 0;
float current_voltage = 0;
float previous_voltage = 0;

// Sensor object
INA226_WE ina226 = INA226_WE(I2C_ADDRESS);

void setup() {
  Serial.begin(115200);
  Wire.begin();
  
  // Initialize PWM
  setupPWM();
  
  // Initialize INA226 sensor
  if (!ina226.init()) {
    Serial.println("ERROR: Failed to initialize INA226 sensor");
    while(1) delay(1000);
  }
  
  // Configure sensor for fast, accurate readings
  ina226.setAverage(AVERAGE_16);
  ina226.setConversionTime(CONV_TIME_588);
  ina226.setResistorRange(0.001,2.0);
  ina226.waitUntilConversionCompleted();
  
  Serial.println("=== Solar MPPT Monitor Started ===");
  
  delay(1000);
}

void loop() {
  // Read sensor values
  current_voltage = ina226.getBusVoltage_V() * (6.25/6.61);
  float current_mA = ina226.getCurrent_mA();
  current_power = ina226.getBusPower();
  
  // Run MPPT P&O Algorithm
  mppt_perturb_observe();
  
  // Update PWM duty cycle
  setDutyCycle(duty_cycle);
  
  // Log data
  logData(current_voltage, current_mA, current_power);
  
  // Store previous values
  previous_power = current_power;
  previous_voltage = current_voltage;
  
  delay(100);
}

void mppt_perturb_observe() {
  String status = "TRACKING";
  
  // Check if we have valid power reading
  if (current_power <= min_power) {
    duty_cycle = 50.0;  // Reset to middle value
    status = "NO_POWER";
    return;
  }
  
  // P&O Algorithm Logic
  float power_change = current_power - previous_power;
  float voltage_change = current_voltage - previous_voltage;
  
  // if (abs(power_change) < 0.5) {
  //   status = "MPP_FOUND";
  //   return;  // We're at maximum power point
  // }

  Serial.print("power_change:");
  Serial.print(power_change);
  Serial.print("\t");
  Serial.print("voltage_change:");
  Serial.println(voltage_change);

  if (power_change > 0) {
    // Power increased
    if (voltage_change > 0) {
      // Voltage increased, continue in same direction
      duty_cycle += delta;
      status = "INCREASE_D";
    } else {
      // Voltage decreased, reverse direction
      duty_cycle -= delta;
      status = "DECREASE_D";
    }
  } else {
    // Power decreased
    if (voltage_change > 0) {
      // Voltage increased, reverse direction
      duty_cycle -= delta;
      status = "DECREASE_D";
    } else {
      // Voltage decreased, continue in same direction
      duty_cycle += delta;
      status = "INCREASE_D";
    }
  }
  
  // Limit duty cycle
  if (duty_cycle < min_duty) duty_cycle = min_duty;
  if (duty_cycle > max_duty) duty_cycle = max_duty;
}

void setupPWM() {
  pinMode(PWM_PIN, OUTPUT);
  
  // Configure Timer1 for fast PWM
  TCCR1A = 0;
  TCCR1B = 0;
  TCNT1 = 0;
  
  TCCR1A = (1 << COM1A1) | (1 << WGM11);
  TCCR1B = (1 << WGM13) | (1 << WGM12) | (1 << CS10);
  
  // Set frequency
  uint32_t icr_value = (16000000UL / PWM_FREQUENCY) - 1;
  ICR1 = icr_value;
  
  // Set initial duty cycle
  setDutyCycle(duty_cycle);
}

void setDutyCycle(float percentage) {
  if (percentage < 0) percentage = 0;
  if (percentage > 100) percentage = 100;
  OCR1A = (uint16_t)((percentage / 100.0) * ICR1);
}

void logData(float voltage, float current_mA, float power_mW) {
  // CSV format for easy data analysis
  Serial.print("millis:");
  Serial.print(millis());
  Serial.print("\t");
  Serial.print("voltage:");
  Serial.print(voltage, 3);
  Serial.print("\t");
  Serial.print("current_mA:");
  Serial.print(current_mA, 2);
  Serial.print("\t");
  Serial.print("power_mW:");
  Serial.print(power_mW, 2);
  Serial.print("\t");
  Serial.print("duty_cycle:");
  Serial.println(duty_cycle, 1);
}
