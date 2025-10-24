/*
 * Solar Panel Data Logger
 * Records Vmpp, Impp, and Pmp to W25Q64 flash memory using INA229
 * Uses DS3231 RTC for accurate timestamps
 * Automatically transmits logged data to external device via TX-3/RX-2
 * Serial Monitor remains on TX-0/RX-1 for debugging
 * Configurable logging interval (default: 15 minutes)
 */

#include "INA229.h"
#include <SPI.h>
#include <Wire.h>
#include <RTClib.h>
#include <SoftwareSerial.h>

// Hardware Configuration
#define INA_SELECT_PIN 9    // SPI select pin for INA229
#define FLASH_CS_PIN 10     // Chip Select pin for W25Q64 flash memory
#define LED_PIN 13          // Status LED
#define EXT_RX_PIN 3        // External device RX (Arduino TX)
#define EXT_TX_PIN 2        // External device TX (Arduino RX)

// W25Q64 Flash Memory Commands
#define CMD_WRITE_ENABLE    0x06
#define CMD_READ_STATUS     0x05
#define CMD_PAGE_PROGRAM    0x02
#define CMD_READ_DATA       0x03
#define CMD_SECTOR_ERASE    0x20
#define CMD_JEDEC_ID        0x9F

// Memory specifications
#define FLASH_SIZE          8388608  // 8MB
#define SECTOR_SIZE         4096     // 4KB per sector
#define PAGE_SIZE           256      // 256 bytes per page
#define RECORD_SIZE         32       // 32 bytes per record
#define DATA_START_SECTOR   1        // Start from sector 1 (skip sector 0)
#define DATA_START_ADDR     4096     // Start address

// Data Record Structure (packed to ensure no padding)
struct DataRecord {
  uint32_t timestamp;
  uint16_t year;
  uint8_t month;
  uint8_t day;
  uint8_t hour;
  uint8_t minute;
  uint8_t second;
  uint8_t reserved1;
  float voltage;
  float current;
  float power;
  uint32_t checksum;
  uint8_t reserved[4];
} __attribute__((packed));

// Configuration (adjustable)
unsigned int LOG_INTERVAL = 5000; // 60000 * 15;  // 60*15 seconds (15 minute) in milliseconds

// INA229 sensor - using SPI interface
INA229 ina229(INA_SELECT_PIN, &SPI);

// DS3231 RTC
RTC_DS3231 rtc;

// External Serial for data transmission (TX-3, RX-2)
SoftwareSerial extSerial(EXT_RX_PIN, EXT_TX_PIN); // RX, TX

// Flash memory management
uint32_t currentAddress = DATA_START_ADDR;
uint32_t currentSector = DATA_START_SECTOR;
uint32_t totalRecords = 0;
bool memoryFull = false;

// Timing variables
unsigned long last_log_time = 0;

void setup() {
  Serial.begin(115200);
  extSerial.begin(9600); // Initialize external serial for data transmission

  pinMode(LED_PIN, OUTPUT);
  pinMode(FLASH_CS_PIN, OUTPUT);
  digitalWrite(FLASH_CS_PIN, HIGH);

  Serial.println(F("=== Solar Data Logger Starting ==="));

  // Initialize I2C for RTC
  Wire.begin();
  delay(100);

  // Initialize RTC
  if (!rtc.begin()) {
    Serial.println(F("ERROR: Couldn't find RTC"));
    blinkError();
    while(1) delay(1000);
  }

  // Check if RTC lost power and set to compile time if needed
  if (rtc.lostPower()) {
    Serial.println(F("RTC lost power, setting to compile time!"));
    rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
  } else {
    Serial.println(F("RTC is running"));
  }

  // Initialize SPI
  SPI.begin();
  SPI.setDataMode(SPI_MODE0);
  SPI.setBitOrder(MSBFIRST);
  SPI.setClockDivider(SPI_CLOCK_DIV4);

  // Initialize INA229
  if (!ina229.begin()) {
    Serial.println(F("ERROR: Failed to initialize INA229 sensor"));
    blinkError();
    while(1) delay(1000);
  }
  Serial.println(F("INA229 sensor initialized"));

  // Configure INA229 for accurate readings
  ina229.setMaxCurrentShunt(2.5, 0.01);  // 2.5A max current, 0.01 ohm shunt

  // Initialize W25Q64 Flash
  Serial.print(F("Initializing W25Q64 flash memory..."));
  if (!initializeFlash()) {
    Serial.println(F("FAILED!"));
    Serial.println(F("Check flash memory connections"));
    blinkError();
    while(1) delay(1000);
  }
  Serial.println(F("OK!"));

  // Load memory status (find where we left off)
  loadMemoryStatus();

  Serial.println(F("\nConfiguration:"));
  Serial.print(F("Log interval: "));
  Serial.print(LOG_INTERVAL / 1000);
  Serial.println(F(" seconds"));
  Serial.print(F("Total records stored: "));
  Serial.println(totalRecords);
  Serial.print(F("Memory usage: "));
  Serial.print((currentAddress * 100) / FLASH_SIZE);
  Serial.println(F("%"));
  Serial.println();

  // Initialize timing
  last_log_time = millis();

  Serial.println(F("Data logging started..."));
  Serial.println(F("Data will be transmitted to external device (TX-3/RX-2)"));
  Serial.println(F("External serial: 9600 baud"));
  Serial.println(F("CSV format: CSV:YYYY-MM-DD,HH:MM:SS,V,I,P"));
  digitalWrite(LED_PIN, HIGH);
  delay(500);
  digitalWrite(LED_PIN, LOW);

  // Display available commands
  displayCommands();
}

void loop() {
  // Check if it's time to log data
  if (millis() - last_log_time >= LOG_INTERVAL) {
    if (!memoryFull) {
      // Read current sensor values
      float voltage = ina229.getBusVoltage();
      float current_mA = ina229.getMilliAmpere();
      float power_mW = ina229.getMilliWatt();

      // Log the current readings
      logPowerData(voltage, current_mA, power_mW);
    } else {
      Serial.println(F("MEMORY FULL! Cannot log more data."));
      digitalWrite(LED_PIN, HIGH);
      delay(100);
      digitalWrite(LED_PIN, LOW);
    }
    last_log_time = millis();
  }

  // Check for Serial commands
  if (Serial.available()) {
    char cmd[20];
    byte idx = 0;
    while (Serial.available() && idx < 19) {
      char c = Serial.read();
      if (c == '\n' || c == '\r') break;
      cmd[idx++] = toupper(c);
      delay(2);
    }
    cmd[idx] = '\0';
    if (idx > 0) processCommand(cmd);
  }

  // Check for extSerial commands
  if (extSerial.available()) {
    char cmd[20];
    byte idx = 0;
    while (extSerial.available() && idx < 19) {
      char c = extSerial.read();
      if (c == '\n' || c == '\r') break;
      cmd[idx++] = toupper(c);
      delay(2);
    }
    cmd[idx] = '\0';
    if (idx > 0) processCommand(cmd);
  }

  // Optional: Print current readings every 5 seconds for monitoring
  // static unsigned long last_print = 0;
  // if (millis() - last_print >= 5000) {
  //   float voltage = ina229.getBusVoltage();
  //   float current_mA = ina229.getMilliAmpere();
  //   float power_mW = ina229.getMilliWatt();
  //   printCurrentStatus(voltage, current_mA, power_mW);
  //   last_print = millis();
  // }

  delay(100);
}

void logPowerData(float voltage, float current_mA, float power_mW) {
  if (memoryFull) return;

  // Create data record
  DataRecord record;
  memset(&record, 0, sizeof(DataRecord));

  // Get current time from RTC
  DateTime now = rtc.now();

  // Fill in timestamp data
  record.timestamp = now.unixtime();
  record.year = now.year();
  record.month = now.month();
  record.day = now.day();
  record.hour = now.hour();
  record.minute = now.minute();
  record.second = now.second();

  // Fill in sensor data (convert mA to A, mW to W for consistency)
  record.voltage = voltage;
  record.current = current_mA / 1000.0;  // Convert mA to A
  record.power = power_mW / 1000.0;      // Convert mW to W

  // Calculate checksum
  record.checksum = calculateChecksum(&record);

  // Check if we need to erase next sector
  uint32_t nextSector = currentAddress / SECTOR_SIZE;
  if (nextSector != currentSector) {
    Serial.print(F("Erasing sector "));
    Serial.println(nextSector);
    eraseSector(nextSector * SECTOR_SIZE);
    currentSector = nextSector;
  }

  // Write record to flash
  if (writeRecord(&record, currentAddress)) {
    // Status indication
    digitalWrite(LED_PIN, HIGH);
    delay(100);
    digitalWrite(LED_PIN, LOW);

    // Print to the serial port
    Serial.println(F("--- Data Logged ---"));
    Serial.print(F("Record #"));
    Serial.println(totalRecords + 1);
    Serial.print(record.year);
    Serial.print(F("-"));
    if (record.month < 10) Serial.print(F("0"));
    Serial.print(record.month);
    Serial.print(F("-"));
    if (record.day < 10) Serial.print(F("0"));
    Serial.print(record.day);
    Serial.print(F(" "));
    if (record.hour < 10) Serial.print(F("0"));
    Serial.print(record.hour);
    Serial.print(F(":"));
    if (record.minute < 10) Serial.print(F("0"));
    Serial.print(record.minute);
    Serial.print(F(":"));
    if (record.second < 10) Serial.print(F("0"));
    Serial.println(record.second);
    Serial.print(F("V="));
    Serial.print(record.voltage, 3);
    Serial.print(F("V, I="));
    Serial.print(record.current, 3);
    Serial.print(F("A, P="));
    Serial.print(record.power, 3);
    Serial.println(F("W"));

    // Send CSV data through TX/RX pins
    sendDataToSerial(&record);
    Serial.println();

    currentAddress += RECORD_SIZE;
    totalRecords++;

    if (currentAddress >= FLASH_SIZE) {
      memoryFull = true;
      Serial.println(F("*** MEMORY FULL ***"));
    }
  } else {
    Serial.println(F("ERROR: Failed to write record to flash"));
    blinkError();
  }
}

// ===== Flash Memory Functions =====

bool initializeFlash() {
  digitalWrite(FLASH_CS_PIN, LOW);
  SPI.transfer(CMD_JEDEC_ID);
  uint8_t mfr = SPI.transfer(0x00);
  uint8_t type = SPI.transfer(0x00);
  uint8_t cap = SPI.transfer(0x00);
  digitalWrite(FLASH_CS_PIN, HIGH);

  Serial.print(F("Flash ID: 0x"));
  Serial.print(mfr, HEX);
  Serial.print(type, HEX);
  Serial.println(cap, HEX);

  return (mfr == 0xEF && type == 0x40 && cap == 0x17);
}

void loadMemoryStatus() {
  Serial.println(F("Scanning flash memory..."));

  currentAddress = DATA_START_ADDR;
  totalRecords = 0;

  // Binary search for last written record
  uint32_t lastValid = DATA_START_ADDR;

  for (uint32_t addr = DATA_START_ADDR; addr < FLASH_SIZE; addr += (SECTOR_SIZE * 10)) {
    DataRecord rec;
    readFlash(addr, (uint8_t*)&rec, sizeof(DataRecord));

    if (rec.timestamp == 0xFFFFFFFF || rec.timestamp == 0) {
      lastValid = findLastValidRecord(addr - (SECTOR_SIZE * 10), addr);
      break;
    }
    lastValid = addr;
  }

  if (lastValid > DATA_START_ADDR) {
    totalRecords = (lastValid - DATA_START_ADDR) / RECORD_SIZE;
    currentAddress = lastValid + RECORD_SIZE;
    currentSector = currentAddress / SECTOR_SIZE;
  }

  Serial.print(F("Found "));
  Serial.print(totalRecords);
  Serial.println(F(" existing records"));
}

uint32_t findLastValidRecord(uint32_t start, uint32_t end) {
  for (uint32_t addr = end; addr >= start; addr -= RECORD_SIZE) {
    DataRecord rec;
    readFlash(addr, (uint8_t*)&rec, sizeof(DataRecord));

    if (rec.timestamp != 0xFFFFFFFF && rec.timestamp != 0) {
      if (validateRecord(&rec)) {
        return addr;
      }
    }

    if (addr <= start) break;
  }
  return start;
}

bool writeRecord(DataRecord* record, uint32_t address) {
  if ((address % PAGE_SIZE) + RECORD_SIZE > PAGE_SIZE) {
    Serial.println(F("ERROR: Record would cross page boundary!"));
    return false;
  }

  writeEnable();

  digitalWrite(FLASH_CS_PIN, LOW);
  SPI.transfer(CMD_PAGE_PROGRAM);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);

  uint8_t* data = (uint8_t*)record;
  for (int i = 0; i < sizeof(DataRecord); i++) {
    SPI.transfer(data[i]);
  }

  digitalWrite(FLASH_CS_PIN, HIGH);

  waitForReady();
  return true;
}

void readFlash(uint32_t address, uint8_t* buffer, uint16_t length) {
  digitalWrite(FLASH_CS_PIN, LOW);
  SPI.transfer(CMD_READ_DATA);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);

  for (uint16_t i = 0; i < length; i++) {
    buffer[i] = SPI.transfer(0x00);
  }

  digitalWrite(FLASH_CS_PIN, HIGH);
}

void writeEnable() {
  digitalWrite(FLASH_CS_PIN, LOW);
  SPI.transfer(CMD_WRITE_ENABLE);
  digitalWrite(FLASH_CS_PIN, HIGH);
  delayMicroseconds(10);
}

void waitForReady() {
  delay(5);
  uint8_t status;
  do {
    digitalWrite(FLASH_CS_PIN, LOW);
    SPI.transfer(CMD_READ_STATUS);
    status = SPI.transfer(0x00);
    digitalWrite(FLASH_CS_PIN, HIGH);
    delay(1);
  } while (status & 0x01);
}

void eraseSector(uint32_t address) {
  writeEnable();

  digitalWrite(FLASH_CS_PIN, LOW);
  SPI.transfer(CMD_SECTOR_ERASE);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);
  digitalWrite(FLASH_CS_PIN, HIGH);

  delay(50);
  waitForReady();
  delay(50);
}

uint32_t calculateChecksum(DataRecord* record) {
  uint32_t sum = 0;
  uint8_t* data = (uint8_t*)record;
  for (int i = 0; i < sizeof(DataRecord) - 8; i++) {
    sum += data[i];
  }
  return sum;
}

bool validateRecord(DataRecord* record) {
  if (record->timestamp == 0 || record->timestamp == 0xFFFFFFFF) {
    return false;
  }
  uint32_t calc = calculateChecksum(record);
  return (calc == record->checksum);
}

// ===== Data Transmission Functions =====

void sendDataToSerial(DataRecord* record) {
  // Send CSV format to external device: Date,Time,Voltage(V),Current(A),Power(W)
  // Format: YYYY-MM-DD,HH:MM:SS,V,I,P

  extSerial.print(F("CSV:"));  // Prefix to identify data lines

  // Date
  extSerial.print(record->year);
  extSerial.print(F("-"));
  if (record->month < 10) extSerial.print(F("0"));
  extSerial.print(record->month);
  extSerial.print(F("-"));
  if (record->day < 10) extSerial.print(F("0"));
  extSerial.print(record->day);
  extSerial.print(F(","));

  // Time
  if (record->hour < 10) extSerial.print(F("0"));
  extSerial.print(record->hour);
  extSerial.print(F(":"));
  if (record->minute < 10) extSerial.print(F("0"));
  extSerial.print(record->minute);
  extSerial.print(F(":"));
  if (record->second < 10) extSerial.print(F("0"));
  extSerial.print(record->second);
  extSerial.print(F(","));

  // Data values
  extSerial.print(record->voltage, 3);
  extSerial.print(F(","));
  extSerial.print(record->current, 3);
  extSerial.print(F(","));
  extSerial.println(record->power, 3);

  // Also print to Serial Monitor for debugging
  Serial.print(F("Sent to external device: CSV:"));
  Serial.print(record->year);
  Serial.print(F("-"));
  if (record->month < 10) Serial.print(F("0"));
  Serial.print(record->month);
  Serial.print(F("-"));
  if (record->day < 10) Serial.print(F("0"));
  Serial.print(record->day);
  Serial.print(F(","));
  if (record->hour < 10) Serial.print(F("0"));
  Serial.print(record->hour);
  Serial.print(F(":"));
  if (record->minute < 10) Serial.print(F("0"));
  Serial.print(record->minute);
  Serial.print(F(":"));
  if (record->second < 10) Serial.print(F("0"));
  Serial.print(record->second);
  Serial.print(F(","));
  Serial.print(record->voltage, 3);
  Serial.print(F(","));
  Serial.print(record->current, 3);
  Serial.print(F(","));
  Serial.println(record->power, 3);
}

// ===== Utility Functions =====

void printCurrentStatus(float voltage, float current_mA, float power_mW) {
  Serial.print(F("Current readings: V="));
  Serial.print(voltage, 2);
  Serial.print(F("V, I="));
  Serial.print(current_mA, 1);
  Serial.print(F("mA, P="));
  Serial.print(power_mW, 1);
  Serial.println(F("mW"));
}

void blinkError() {
  for (int i = 0; i < 5; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(200);
    digitalWrite(LED_PIN, LOW);
    delay(200);
  }
}

// Configuration function
void setLogInterval(unsigned long seconds) {
  LOG_INTERVAL = seconds * 1000;
  Serial.print(F("Log interval set to "));
  Serial.print(seconds);
  Serial.println(F(" seconds"));
}

// ===== Serial Command Functions =====

// Helper functions to print to both Serial and extSerial
void printToBoth(const char* str) {
  Serial.print(str);
  extSerial.print(str);
}

void printToBoth(const __FlashStringHelper* str) {
  Serial.print(str);
  extSerial.print(str);
}

void printToBoth(int val) {
  Serial.print(val);
  extSerial.print(val);
}

void printToBoth(unsigned int val) {
  Serial.print(val);
  extSerial.print(val);
}

void printToBoth(long val) {
  Serial.print(val);
  extSerial.print(val);
}

void printToBoth(unsigned long val) {
  Serial.print(val);
  extSerial.print(val);
}

void printToBoth(float val, int decimals) {
  Serial.print(val, decimals);
  extSerial.print(val, decimals);
}

void printlnToBoth(const char* str) {
  Serial.println(str);
  extSerial.println(str);
}

void printlnToBoth(const __FlashStringHelper* str) {
  Serial.println(str);
  extSerial.println(str);
}

void printlnToBoth(int val) {
  Serial.println(val);
  extSerial.println(val);
}

void printlnToBoth(unsigned int val) {
  Serial.println(val);
  extSerial.println(val);
}

void printlnToBoth(long val) {
  Serial.println(val);
  extSerial.println(val);
}

void printlnToBoth(unsigned long val) {
  Serial.println(val);
  extSerial.println(val);
}

void printlnToBoth() {
  Serial.println();
  extSerial.println();
}

void processCommand(char* cmd) {
  if (strcmp(cmd, "LIST") == 0 || strcmp(cmd, "EXTRACT") == 0 || strcmp(cmd, "SEND") == 0) {
    extractAllData();
  } else if (strcmp(cmd, "CLEAR") == 0 || strcmp(cmd, "ERASE") == 0 || strcmp(cmd, "DELETE") == 0) {
    eraseAllData();
  } else if (strcmp(cmd, "STATUS") == 0) {
    showStatus();
  } else if (strcmp(cmd, "INFO") == 0) {
    showFlashInfo();
  } else if (strcmp(cmd, "VERIFY") == 0) {
    verifyAllData();
  } else if (strcmp(cmd, "HELP") == 0) {
    displayCommands();
  } else {
    printToBoth(cmd);
    printlnToBoth(F("  Unknown command. Type HELP for command list."));
  }
}

void extractAllData() {
  printlnToBoth(F("\n======================================"));
  printlnToBoth(F("       EXTRACTING ALL DATA"));
  printlnToBoth(F("======================================"));
  printlnToBoth(F("CSV:Date,Time,Voltage(V),Current(A),Power(W)"));
  printlnToBoth(F("--------------------------------------"));

  uint32_t recordCount = 0;

  for (uint32_t addr = DATA_START_ADDR; addr < currentAddress; addr += RECORD_SIZE) {
    DataRecord rec;
    readFlash(addr, (uint8_t*)&rec, sizeof(DataRecord));

    if (validateRecord(&rec)) {
      // Send CSV format to external device
      sendDataToSerial(&rec);
      recordCount++;
    }
  }

  printlnToBoth(F("--------------------------------------"));
  printToBoth(F("Total records extracted: "));
  printlnToBoth(recordCount);
  printlnToBoth(F("======================================\n"));
}

void eraseAllData() {
  printlnToBoth(F("\n*** WARNING: ERASING ALL DATA ***"));
  printlnToBoth(F("This will delete all stored records!"));
  printlnToBoth(F("Type YES to confirm or anything else to cancel:"));

  // Wait for confirmation from either Serial or extSerial
  unsigned long startTime = millis();
  while (!Serial.available() && !extSerial.available() && (millis() - startTime < 10000)) {
    delay(100);
  }

  if (!Serial.available() && !extSerial.available()) {
    printlnToBoth(F("Timeout - operation cancelled"));
    return;
  }

  char confirmation[10];
  byte idx = 0;

  // Read from whichever serial port has data
  if (Serial.available()) {
    while (Serial.available() && idx < 9) {
      char c = Serial.read();
      if (c == '\n' || c == '\r') break;
      confirmation[idx++] = toupper(c);
      delay(2);
    }
  } else if (extSerial.available()) {
    while (extSerial.available() && idx < 9) {
      char c = extSerial.read();
      if (c == '\n' || c == '\r') break;
      confirmation[idx++] = toupper(c);
      delay(2);
    }
  }
  confirmation[idx] = '\0';

  if (strcmp(confirmation, "YES") != 0) {
    printlnToBoth(F("Operation cancelled"));
    return;
  }

  printlnToBoth(F("\nErasing flash memory..."));
  printlnToBoth(F("This may take a while..."));

  // Calculate how many sectors to erase
  uint32_t sectorsToErase = (currentAddress / SECTOR_SIZE) + 1;
  if (sectorsToErase < 10) sectorsToErase = 10; // Erase at least 10 sectors

  for (uint32_t s = DATA_START_SECTOR; s <= sectorsToErase; s++) {
    eraseSector(s * SECTOR_SIZE);

    // Progress indication
    if (s % 5 == 0) {
      printToBoth(F("."));
      digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    }
  }

  digitalWrite(LED_PIN, LOW);

  // Reset memory management variables
  currentAddress = DATA_START_ADDR;
  currentSector = DATA_START_SECTOR;
  totalRecords = 0;
  memoryFull = false;

  printlnToBoth(F("\n\n*** ERASE COMPLETE ***"));
  printlnToBoth(F("All data has been cleared!"));
  printlnToBoth(F("Memory reset to initial state.\n"));
}

void showStatus() {
  printlnToBoth(F("\n======================================"));
  printlnToBoth(F("       SYSTEM STATUS"));
  printlnToBoth(F("======================================"));

  // Get current RTC time
  DateTime now = rtc.now();
  printToBoth(F("Current Time: "));
  printToBoth((int)now.year());
  printToBoth(F("-"));
  if (now.month() < 10) printToBoth(F("0"));
  printToBoth((int)now.month());
  printToBoth(F("-"));
  if (now.day() < 10) printToBoth(F("0"));
  printToBoth((int)now.day());
  printToBoth(F(" "));
  if (now.hour() < 10) printToBoth(F("0"));
  printToBoth((int)now.hour());
  printToBoth(F(":"));
  if (now.minute() < 10) printToBoth(F("0"));
  printToBoth((int)now.minute());
  printToBoth(F(":"));
  if (now.second() < 10) printToBoth(F("0"));
  printlnToBoth((int)now.second());

  printlnToBoth(F("--------------------------------------"));
  printToBoth(F("Total Records: "));
  printlnToBoth(totalRecords);
  printToBoth(F("Current Address: 0x"));
  Serial.println(currentAddress, HEX);
  extSerial.println(currentAddress, HEX);
  printToBoth(F("Current Sector: "));
  printlnToBoth(currentSector);
  printToBoth(F("Memory Used: "));
  printToBoth((int)((currentAddress * 100) / FLASH_SIZE));
  printlnToBoth(F("%"));
  printToBoth(F("Bytes Used: "));
  printToBoth(currentAddress);
  printToBoth(F(" / "));
  printlnToBoth(FLASH_SIZE);
  printToBoth(F("Memory Full: "));
  printlnToBoth(memoryFull ? F("YES") : F("NO"));
  printToBoth(F("Max Capacity: "));
  printToBoth(FLASH_SIZE / RECORD_SIZE);
  printlnToBoth(F(" records"));
  printToBoth(F("Remaining: "));
  printToBoth((FLASH_SIZE - currentAddress) / RECORD_SIZE);
  printlnToBoth(F(" records"));
  printToBoth(F("Log Interval: "));
  printToBoth(LOG_INTERVAL / 1000);
  printlnToBoth(F(" seconds"));
  printlnToBoth(F("======================================\n"));
}

void showFlashInfo() {
  printlnToBoth(F("\n======================================"));
  printlnToBoth(F("       FLASH MEMORY INFO"));
  printlnToBoth(F("======================================"));
  printToBoth(F("Flash Size: "));
  printToBoth(FLASH_SIZE / 1024);
  printlnToBoth(F(" KB"));
  printToBoth(F("Sector Size: "));
  printToBoth(SECTOR_SIZE);
  printlnToBoth(F(" bytes"));
  printToBoth(F("Page Size: "));
  printToBoth(PAGE_SIZE);
  printlnToBoth(F(" bytes"));
  printToBoth(F("Record Size: "));
  printToBoth(RECORD_SIZE);
  printlnToBoth(F(" bytes"));
  printToBoth(F("Max Records: "));
  printToBoth(FLASH_SIZE / RECORD_SIZE);
  printlnToBoth(F(" records"));
  printlnToBoth(F("======================================\n"));
}

void verifyAllData() {
  printlnToBoth(F("\n======================================"));
  printlnToBoth(F("       DATA VERIFICATION"));
  printlnToBoth(F("======================================"));
  printlnToBoth(F("Checking all records...\n"));

  uint32_t validCount = 0;
  uint32_t invalidCount = 0;
  uint32_t emptyCount = 0;

  for (uint32_t addr = DATA_START_ADDR; addr < currentAddress; addr += RECORD_SIZE) {
    DataRecord rec;
    readFlash(addr, (uint8_t*)&rec, sizeof(DataRecord));

    if (rec.timestamp == 0xFFFFFFFF || rec.timestamp == 0) {
      emptyCount++;
    } else if (validateRecord(&rec)) {
      validCount++;
    } else {
      invalidCount++;
      printToBoth(F("CORRUPT RECORD at address 0x"));
      Serial.println(addr, HEX);
      extSerial.println(addr, HEX);
    }
  }

  printlnToBoth(F("\n--------------------------------------"));
  printToBoth(F("Valid Records: "));
  printlnToBoth(validCount);
  printToBoth(F("Invalid Records: "));
  printlnToBoth(invalidCount);
  printToBoth(F("Empty Slots: "));
  printlnToBoth(emptyCount);
  printToBoth(F("Total Scanned: "));
  printlnToBoth(validCount + invalidCount + emptyCount);

  if (invalidCount == 0) {
    printlnToBoth(F("\nStatus: ALL DATA OK"));
  } else {
    printlnToBoth(F("\nStatus: DATA CORRUPTION DETECTED!"));
  }
  printlnToBoth(F("======================================\n"));
}

void displayCommands() {
  printlnToBoth(F("\n======================================"));
  printlnToBoth(F("       AVAILABLE COMMANDS"));
  printlnToBoth(F("======================================"));
  printlnToBoth(F("LIST     - Extract and transmit all data"));
  printlnToBoth(F("CLEAR    - Erase all data (requires confirmation)"));
  printlnToBoth(F("STATUS   - Show system status"));
  printlnToBoth(F("INFO     - Show flash memory info"));
  printlnToBoth(F("VERIFY   - Verify data integrity"));
  printlnToBoth(F("HELP     - Display this menu"));
  printlnToBoth(F("--------------------------------------"));
  printlnToBoth(F("External Device: TX-3/RX-2 @ 9600 baud"));
  printlnToBoth(F("Data is automatically transmitted after"));
  printlnToBoth(F("each log in CSV format"));
  printlnToBoth(F("======================================\n"));
}
