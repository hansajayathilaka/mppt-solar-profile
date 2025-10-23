/*
- INA226 Data Logger with DS3231 RTC - Dual Calibration System
- Records voltage, current, power every second with timestamps
- Layer 1: Hardware shunt resistor calibration (20 mOhm, 10A)
- Layer 2: Fluke curve fitting calibration
- Optimized for Arduino Nano's limited memory
*/

#include <Wire.h>
#include <INA226_WE.h>
#include <SPI.h>
#include <SD.h>
#include <RTClib.h>

// Hardware Configuration
#define I2C_ADDRESS 0x40
#define SD_CS_PIN 10
#define LED_PIN 13

// INA226 Register addresses for direct calibration
#define INA226_REG_CONFIG     0x00
#define INA226_REG_SHUNT_V    0x01
#define INA226_REG_BUS_V      0x02
#define INA226_REG_POWER      0x03
#define INA226_REG_CURRENT    0x04
#define INA226_REG_CALIB      0x05

// Configuration
const char LOG_FILENAME[] PROGMEM = "DATALOG.CSV";
const unsigned long LOG_INTERVAL = 1000;  // 1 second

// =============================================================================
// CALIBRATION SECTION - Dual Layer Calibration System
// =============================================================================

// Layer 1: Hardware shunt resistor calibration
#define INA226_SHUNT_RESISTOR 0.02    // 20 mOhm shunt resistor
#define INA226_MAX_CURRENT 10.0       // 10A maximum current

// Layer 2: Fluke curve fitting calibration factors
const float VOLTAGE_CORRECTION = 1.0;        // No voltage correction (as requested)
const float VOLTAGE_OFFSET = 0.0;            // No voltage offset (as requested)
const float CURRENT_OFFSET = 2.1857;         // Current calibration offset (from your spec)
const float CURRENT_DIVISOR = 2.0784;        // Current calibration divisor (from your spec)
const bool CURVE_FITTING = true;             // Enable/disable curve fitting layer

// =============================================================================

// Sensors
INA226_WE ina226 = INA226_WE(I2C_ADDRESS);
RTC_DS3231 rtc;

// Variables
bool sdOK = false;
bool rtcOK = false;
unsigned long lastLog = 0;
int sdErrors = 0;
unsigned long lastSDCheck = 0;

// Direct register access functions for hardware calibration
void writeRegister(uint8_t reg, uint16_t value) {
  Wire.beginTransmission(I2C_ADDRESS);
  Wire.write(reg);
  Wire.write((value >> 8) & 0xFF); // MSB
  Wire.write(value & 0xFF);        // LSB
  Wire.endTransmission();
}

uint16_t readRegister(uint8_t reg) {
  Wire.beginTransmission(I2C_ADDRESS);
  Wire.write(reg);
  Wire.endTransmission();

  Wire.requestFrom(I2C_ADDRESS, 2);
  if (Wire.available() >= 2) {
    uint16_t value = Wire.read() << 8; // MSB
    value |= Wire.read();              // LSB
    return value;
  }
  return 0;
}

bool initINA226_DualCalibration() {
  // Initialize INA226 with enhanced accuracy settings using library
  if (ina226.init()) {
    // Configure INA226 for accurate readings
    ina226.setAverage(AVERAGE_64);           // 64x averaging for better accuracy
    ina226.setConversionTime(CONV_TIME_1100); // Longer conversion time for precision
    ina226.setResistorRange(INA226_SHUNT_RESISTOR, INA226_MAX_CURRENT); // 20 mOhm, 10A
    
    // Layer 1: Hardware calibration using direct register access
    // For max current of 10.0A and shunt resistor of 0.02Ω:
    // Current_LSB = 10.0A / 32768 = 0.000305176A = 0.305176mA
    // Calibration = 0.00512 / (0.000305176 * 0.02) = 838.86 ≈ 839
    writeRegister(INA226_REG_CALIB, 839);
    
    Serial.println(F("INA226: Dual calibration system initialized"));
    Serial.println(F("Layer 1 - Hardware Calibration:"));
    Serial.print(F("  Shunt resistor: ")); Serial.print(INA226_SHUNT_RESISTOR * 1000, 1); Serial.println(F(" mOhm"));
    Serial.print(F("  Max current: ")); Serial.print(INA226_MAX_CURRENT, 1); Serial.println(F("A"));
    Serial.print(F("  Calibration register: ")); Serial.println(839);
    Serial.println(F("Layer 2 - Fluke Curve Fitting:"));
    Serial.print(F("  Voltage: V_real = V_reading × ")); Serial.println(VOLTAGE_CORRECTION, 6);
    Serial.print(F("  Current: I_real = (I_reading + ")); Serial.print(CURRENT_OFFSET, 4);
    Serial.print(F(") ÷ ")); Serial.println(CURRENT_DIVISOR, 4);
    Serial.println();
    
    ina226.waitUntilConversionCompleted(); // Wait for initial conversion
    return true;
  }
  return false;
}

float getCalibratedVoltage() {
  ina226.waitUntilConversionCompleted(); // Wait for accurate conversion
  float v_raw = ina226.getBusVoltage_V();
  if (!CURVE_FITTING) {
    return v_raw;  // No voltage correction as requested
  } else {
    // Layer 2: Apply Fluke curve fitting calibration
    return (v_raw + VOLTAGE_OFFSET) / VOLTAGE_DIVISOR;
  }
}

float getCalibratedCurrent() {
  ina226.waitUntilConversionCompleted(); // Wait for accurate conversion
  float i_raw = ina226.getCurrent_mA();
  if (!CURVE_FITTING) {
    return i_raw;  // No current correction as requested
  } else {
    // Layer 2: Apply Fluke curve fitting calibration
    return (i_raw + CURRENT_OFFSET) / CURRENT_DIVISOR;
  }
}

float getCalibratedPower() {
  // Calculate power from calibrated voltage and current
  float v_cal = getCalibratedVoltage();
  float i_cal = getCalibratedCurrent();
  return v_cal * i_cal;
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  pinMode(SD_CS_PIN, OUTPUT);
  pinMode(LED_PIN, OUTPUT);

  Serial.println(F("=== Solar Data Logger - Dual Calibration System ==="));

  // Init RTC
  if (rtc.begin()) {
    rtcOK = true;
    Serial.println(F("RTC: OK"));
    if (rtc.lostPower()) {
      rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
    }
  } else {
    Serial.println(F("RTC: FAILED"));
  }

  // Init INA226 with dual calibration system
  if (initINA226_DualCalibration()) {
    Serial.println(F("Ready for calibrated data logging"));
  } else {
    Serial.println(F("INA226: FAILED"));
    while(1) delay(1000);
  }

  // Init SD
  digitalWrite(SD_CS_PIN, HIGH);
  delay(100);

  if (SD.begin(SD_CS_PIN)) {
    sdOK = true;
    Serial.println(F("SD: OK"));

    // Create header if new file
    File f = SD.open("DATALOG.CSV", FILE_WRITE);
    if (f) {
      if (f.size() == 0) {
        f.println(F("Date,Time,Vmpp(V),Impp(mA),Pmp(mW)"));
      }
      f.close();
    }
  } else {
    Serial.println(F("SD: FAILED"));
  }

  Serial.println(F("Logging every 1 second with dual-layer calibrated readings..."));
  Serial.println(F("Format: DateTime | V | I | P"));
  Serial.println();

  lastLog = millis();

  // Ready blink
  digitalWrite(LED_PIN, HIGH);
  delay(500);
  digitalWrite(LED_PIN, LOW);
}

void loop() {
  // Check SD card health every 10 seconds
  if (millis() - lastSDCheck >= 10000) {
    checkSDHealth();
    lastSDCheck = millis();
  }

  if (millis() - lastLog >= LOG_INTERVAL) {
    if (rtcOK) {
      DateTime now = rtc.now();
      
      // Read sensor with dual calibration system
      float v_corrected = getCalibratedVoltage();
      float i_corrected = getCalibratedCurrent();
      float p_corrected = getCalibratedPower();
      
      // Log dual-calibrated data
      logData(now, v_corrected, i_corrected, p_corrected);
    }

    lastLog = millis();
  }

  delay(10);
}

void logData(DateTime dt, float voltage, float current, float power) {
  // Data validation
  if (voltage < 0 || voltage > 50) {  // Adjust limits as needed
    Serial.println(F("Warning: Voltage out of range"));
    return;
  }
  if (abs(current) > 10000) {  // 10A limit in mA
    Serial.println(F("Warning: Current out of range"));
    return;
  }

  // Print to serial (using char arrays to save memory)
  char buffer[60];  // Temp buffer for formatting

  // Format date/time
  sprintf(buffer, "%04d/%02d/%02d,%02d:%02d:%02d",
          dt.year(), dt.month(), dt.day(),
          dt.hour(), dt.minute(), dt.second());
  Serial.print(buffer);
  Serial.print(',');

  // Format sensor data with comprehensive logging
  Serial.print(" | V: "); Serial.print(voltage, 3); Serial.print("V");
  Serial.print(" | I: "); Serial.print(current, 2); Serial.print("mA");
  Serial.print(" | P: "); Serial.print(power, 2); Serial.println("mW");

  // Save to SD if available
  if (sdOK) {
    // Ensure CS pin is high before operation
    digitalWrite(SD_CS_PIN, HIGH);
    delay(1);

    File f = SD.open("DATALOG.CSV", FILE_WRITE);

    if (f) {
      // Write same format to SD
      f.print(buffer);
      f.print(',');
      f.print(voltage, 3);
      f.print(',');
      f.print(current, 2);
      f.print(',');
      f.println(power, 2);
      f.flush();  // Force write
      f.close();
      
      // Reset error counter on success
      sdErrors = 0;
      
      // Quick success blink
      digitalWrite(LED_PIN, HIGH);
      delay(20);
      digitalWrite(LED_PIN, LOW);
      
    } else {
      sdErrors++;
      Serial.print(F("SD error #"));
      Serial.println(sdErrors);
      
      // Try to recover after multiple errors
      if (sdErrors >= 3) {
        Serial.println(F("Attempting SD recovery..."));
        recoverSDCard();
      }
    }
  }
}

void checkSDHealth() {
  if (!sdOK) return;

  // Quick SD card health check
  File f = SD.open("DATALOG.CSV");
  if (f) {
    f.close();
    // SD is responsive
    if (sdErrors > 0) {
      Serial.println(F("SD recovered"));
      sdErrors = 0;
    }
  } else {
    sdErrors++;
    if (sdErrors >= 2) {
      Serial.println(F("SD health check failed"));
      recoverSDCard();
    }
  }
}

void recoverSDCard() {
  Serial.println(F("Recovering SD card..."));

  // Reset CS pin
  digitalWrite(SD_CS_PIN, HIGH);
  delay(100);
  digitalWrite(SD_CS_PIN, LOW);
  delay(100);
  digitalWrite(SD_CS_PIN, HIGH);
  delay(100);

  // Try to reinitialize
  if (SD.begin(SD_CS_PIN)) {
    sdOK = true;
    sdErrors = 0;
    Serial.println(F("SD recovery successful!"));

    // Verify file still exists and is writable
    File f = SD.open("DATALOG.CSV", FILE_WRITE);
    if (f) {
      f.close();
      Serial.println(F("SD file access confirmed"));
    } else {
      Serial.println(F("Warning: Cannot access log file"));
    }
  } else {
    sdOK = false;
    Serial.println(F("SD recovery failed - continuing without SD"));
  }
}

void blinkError() {
  for (int i = 0; i < 5; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(200);
    digitalWrite(LED_PIN, LOW);
    delay(200);
  }
}
