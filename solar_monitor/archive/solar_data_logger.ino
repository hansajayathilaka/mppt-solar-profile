/*
 * Solar Panel Data Logger
 * Records Vmpp, Impp, and Pmp to SD card using INA226 and HW-125 module
 * Configurable logging interval (default: 1 minute)
 */

#include <Wire.h>
#include <INA226_WE.h>
#include <SPI.h>
#include <SD.h>

// Hardware Configuration
#define I2C_ADDRESS 0x40
#define SD_CS_PIN 10        // Chip Select pin for HW-125 SD module
#define LED_PIN 13          // Status LED

// Configuration (adjustable)
unsigned long LOG_INTERVAL = 60000;  // 60 seconds (1 minute) in milliseconds
const char* LOG_FILENAME = "data.txt";

// INA226 sensor
INA226_WE ina226 = INA226_WE(I2C_ADDRESS);

// Timing variables
unsigned long last_log_time = 0;

void setup() {
  Serial.begin(115200);
  Wire.begin();
  pinMode(LED_PIN, OUTPUT);
  
  Serial.println("=== Solar Data Logger Starting ===");
  
  // Initialize INA226
  if (!ina226.init()) {
    Serial.println("ERROR: Failed to initialize INA226 sensor");
    blinkError();
    while(1) delay(1000);
  }
  
  // Configure INA226 for accurate readings
  ina226.setAverage(AVERAGE_64);
  ina226.setConversionTime(CONV_TIME_1100);
  ina226.waitUntilConversionCompleted();
  
  // Initialize SD card
  Serial.print("Initializing SD card...");
  if (!SD.begin(SD_CS_PIN)) {
    Serial.println("initialization failed. Things to check:");
    Serial.println("1. is a card inserted?");
    Serial.println("2. is your wiring correct?");
    Serial.println("3. did you change the chipSelect pin to match your shield or module?");
    Serial.println("Note: press reset button on the board and reopen this Serial Monitor after fixing your issue!");
    blinkError();
    while(1) delay(1000);
  }
  
  Serial.println("initialization done.");
  
  // Test file creation by writing header
  Serial.print("Testing file creation...");
  createCSVHeader();
  
  // Additional SD card info for debugging
  Serial.print("SD card type: ");
  switch (SD.type()) {
    case SD_CARD_TYPE_SD1:
      Serial.println("SD1");
      break;
    case SD_CARD_TYPE_SD2:
      Serial.println("SD2");
      break;
    case SD_CARD_TYPE_SDHC:
      Serial.println("SDHC");
      break;
    default:
      Serial.println("Unknown");
  }
  
  Serial.println("Configuration:");
  Serial.print("Log interval: ");
  Serial.print(LOG_INTERVAL / 1000);
  Serial.println(" seconds");
  Serial.print("Log file: ");
  Serial.println(LOG_FILENAME);
  Serial.println();
  
  // Initialize timing
  last_log_time = millis();
  
  Serial.println("Data logging started...");
  digitalWrite(LED_PIN, HIGH);
  delay(500);
  digitalWrite(LED_PIN, LOW);
}

void loop() {
  // Check if it's time to log data
  if (millis() - last_log_time >= LOG_INTERVAL) {
    // Read current sensor values
    float voltage = ina226.getBusVoltage_V();
    float current_mA = ina226.getCurrent_mA();
    float power_mW = ina226.getBusPower();
    
    // Log the current readings
    logPowerData(voltage, current_mA, power_mW);
    last_log_time = millis();
  }
  
  // Print current readings every 5 seconds for monitoring
  static unsigned long last_print = 0;
  if (millis() - last_print >= 5000) {
    float voltage = ina226.getBusVoltage_V();
    float current_mA = ina226.getCurrent_mA();
    float power_mW = ina226.getBusPower();
    printCurrentStatus(voltage, current_mA, power_mW);
    last_print = millis();
  }
  
  delay(100);
}

void logPowerData(float voltage, float current_mA, float power_mW) {
  // Create timestamp
  unsigned long timestamp = millis() / 1000;  // Convert to seconds
  
  // Make a string for assembling the data to log (following working example pattern)
  String dataString = "";
  dataString += String(timestamp);
  dataString += ",";
  dataString += String(voltage, 3);
  dataString += ",";
  dataString += String(current_mA, 2);
  dataString += ",";
  dataString += String(power_mW, 2);
  
  // Open the file. Note that only one file can be open at a time,
  // so you have to close this one before opening another.
  File dataFile = SD.open(LOG_FILENAME, FILE_WRITE);
  
  // If the file is available, write to it:
  if (dataFile) {
    dataFile.println(dataString);
    dataFile.close();
    
    // Status indication
    digitalWrite(LED_PIN, HIGH);
    delay(100);
    digitalWrite(LED_PIN, LOW);
    
    // Print to the serial port too:
    Serial.println("--- Data Logged ---");
    Serial.println(dataString);
    Serial.println();
    
  } else {
    // If the file isn't open, pop up an error:
    Serial.print("error opening ");
    Serial.println(LOG_FILENAME);
    blinkError();
  }
}

void createCSVHeader() {
  // Test file creation and add header
  Serial.print("Attempting to create/open file: ");
  Serial.println(LOG_FILENAME);
  
  File dataFile = SD.open(LOG_FILENAME, FILE_WRITE);
  if (dataFile) {
    Serial.println("File opened successfully!");
    
    // Only write header if file is empty (new file)
    if (dataFile.size() == 0) {
      dataFile.println("Timestamp(s),Vmpp(V),Impp(mA),Pmp(mW)");
      Serial.println("CSV header written to file");
    } else {
      Serial.print("File already exists with size: ");
      Serial.print(dataFile.size());
      Serial.println(" bytes");
    }
    dataFile.close();
    Serial.println("File closed successfully");
  } else {
    Serial.println("FAILED to open file!");
    Serial.println("Trying alternative approach...");
    
    // Try a different approach - create a simple test file
    File testFile = SD.open("test.txt", FILE_WRITE);
    if (testFile) {
      testFile.println("test");
      testFile.close();
      Serial.println("Test file created successfully - SD card is working");
      
      // Now try our original file again
      delay(100);
      File dataFile2 = SD.open(LOG_FILENAME, FILE_WRITE);
      if (dataFile2) {
        dataFile2.println("Timestamp(s),Vmpp(V),Impp(mA),Pmp(mW)");
        dataFile2.close();
        Serial.println("Original file created on second attempt");
      } else {
        Serial.println("Still cannot create original file");
      }
    } else {
      Serial.println("Cannot create any files - SD card issue");
    }
  }
}

void printCurrentStatus(float voltage, float current_mA, float power_mW) {
  Serial.print("Current readings: V=");
  Serial.print(voltage, 2);
  Serial.print("V, I=");
  Serial.print(current_mA, 1);
  Serial.print("mA, P=");
  Serial.print(power_mW, 1);
  Serial.println("mW");
}

void blinkError() {
  for (int i = 0; i < 5; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(200);
    digitalWrite(LED_PIN, LOW);
    delay(200);
  }
}

// Configuration functions (call these in setup() to change settings)
void setLogInterval(unsigned long seconds) {
  LOG_INTERVAL = seconds * 1000;
  Serial.print("Log interval set to ");
  Serial.print(seconds);
  Serial.println(" seconds");
}

void setLogFilename(const char* filename) {
  // Note: This would require dynamic memory allocation
  // For simplicity, edit LOG_FILENAME at the top of the file
  Serial.print("To change filename, edit LOG_FILENAME in code to: ");
  Serial.println(filename);
}