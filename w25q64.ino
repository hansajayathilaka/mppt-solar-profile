#include <SPI.h>
#include <SoftwareSerial.h>

SoftwareSerial modemSerial(7, 8); // RX=7, TX=8

// W25Q64 Flash Memory Commands
#define CMD_WRITE_ENABLE    0x06
#define CMD_READ_STATUS     0x05
#define CMD_PAGE_PROGRAM    0x02
#define CMD_READ_DATA       0x03
#define CMD_SECTOR_ERASE    0x20
#define CMD_JEDEC_ID        0x9F

#define CS_PIN 10

// Memory specifications
#define FLASH_SIZE          8388608  // 8MB
#define SECTOR_SIZE         4096     // 4KB per sector
#define PAGE_SIZE           256      // 256 bytes per page
#define RECORD_SIZE         32       // 32 bytes per record
#define DATA_START_SECTOR   1        // Start from sector 1 (skip sector 0)
#define DATA_START_ADDR     4096     // Start address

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
};

// Global variables
uint32_t currentAddress = DATA_START_ADDR;
uint32_t currentSector = DATA_START_SECTOR;
uint32_t totalRecords = 0;
bool memoryFull = false;
unsigned long lastLogTime = 0;

void setup() {
  Serial.begin(115200);
  modemSerial.begin(9600);
  
  pinMode(CS_PIN, OUTPUT);
  digitalWrite(CS_PIN, HIGH);
  
  SPI.begin();
  SPI.setDataMode(SPI_MODE0);
  SPI.setBitOrder(MSBFIRST);
  SPI.setClockDivider(SPI_CLOCK_DIV4);
  
  Serial.println("=== W25Q64 Data Logger ===");
  modemSerial.println("=== System Starting ===");
  
  if (initializeFlash()) {
    Serial.println("Flash OK!");
    modemSerial.println("Flash OK!");
    
    loadMemoryStatus();
    displayCommands(true);
  } else {
    Serial.println("Flash FAILED!");
    modemSerial.println("Flash FAILED!");
    while(1);
  }
  
  lastLogTime = millis();
}

void loop() {
  // Log data every 5 seconds
  if (millis() - lastLogTime >= 5000) {
    if (!memoryFull) {
      logSensorData();
    } else {
      Serial.println("MEMORY FULL!");
      modemSerial.println("MEMORY FULL!");
      delay(30000);
    }
    lastLogTime = millis();
  }
  
  // Check Serial commands
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    processCommand(cmd, true);
  }
  
  // Check modem commands
  if (modemSerial.available()) {
    String cmd = modemSerial.readStringUntil('\n');
    processCommand(cmd, false);
  }
}

bool initializeFlash() {
  digitalWrite(CS_PIN, LOW);
  SPI.transfer(CMD_JEDEC_ID);
  uint8_t mfr = SPI.transfer(0x00);
  uint8_t type = SPI.transfer(0x00);
  uint8_t cap = SPI.transfer(0x00);
  digitalWrite(CS_PIN, HIGH);
  
  Serial.print("ID: 0x");
  Serial.print(mfr, HEX);
  Serial.print(type, HEX);
  Serial.println(cap, HEX);
  
  return (mfr == 0xEF && type == 0x40 && cap == 0x17);
}

void loadMemoryStatus() {
  Serial.println("Scanning memory...");
  modemSerial.println("Scanning memory...");
  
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
  
  Serial.print("Found ");
  Serial.print(totalRecords);
  Serial.println(" records");
  
  modemSerial.print("Records: ");
  modemSerial.println(totalRecords);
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

void logSensorData() {
  if (memoryFull) return;
  
  DataRecord record;
  memset(&record, 0, sizeof(DataRecord));
  
  unsigned long now = millis() / 1000;
  record.timestamp = now;
  record.year = 2024;
  record.month = 12;
  record.day = 19;
  record.hour = (now / 3600) % 24;
  record.minute = (now / 60) % 60;
  record.second = now % 60;
  
  record.voltage = analogRead(A0) * (5.0 / 1023.0);
  record.current = analogRead(A1) * (5.0 / 1023.0);
  record.power = record.voltage * record.current;
  
  record.checksum = calculateChecksum(&record);
  
  // Check if we need to erase next sector
  uint32_t nextSector = currentAddress / SECTOR_SIZE;
  if (nextSector != currentSector) {
    Serial.print("Erasing sector ");
    Serial.println(nextSector);
    eraseSector(nextSector * SECTOR_SIZE);
    currentSector = nextSector;
  }
  
  if (writeRecord(&record, currentAddress)) {
    String log = "[" + String(totalRecords + 1) + "] V:" + 
                 String(record.voltage, 2) + "V I:" + 
                 String(record.current, 2) + "A P:" + 
                 String(record.power, 2) + "W";
    
    Serial.println(log);
    
    // Send CSV to modem
    String csv = String(record.year) + "-";
    if (record.month < 10) csv += "0";
    csv += String(record.month) + "-";
    if (record.day < 10) csv += "0";
    csv += String(record.day) + ",";
    if (record.hour < 10) csv += "0";
    csv += String(record.hour) + ":";
    if (record.minute < 10) csv += "0";
    csv += String(record.minute) + ":";
    if (record.second < 10) csv += "0";
    csv += String(record.second) + ",";
    csv += String(record.voltage, 3) + ",";
    csv += String(record.current, 3) + ",";
    csv += String(record.power, 3);
    
    modemSerial.println(csv);
    
    currentAddress += RECORD_SIZE;
    totalRecords++;
    
    if (currentAddress >= FLASH_SIZE) {
      memoryFull = true;
      Serial.println("*** MEMORY FULL ***");
      modemSerial.println("*** MEMORY FULL ***");
    }
  }
}

bool writeRecord(DataRecord* record, uint32_t address) {
  if ((address % PAGE_SIZE) + RECORD_SIZE > PAGE_SIZE) {
    Serial.println("ERROR: Record would cross page boundary!");
    return false;
  }
  
  writeEnable();
  
  digitalWrite(CS_PIN, LOW);
  SPI.transfer(CMD_PAGE_PROGRAM);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);
  
  uint8_t* data = (uint8_t*)record;
  for (int i = 0; i < sizeof(DataRecord); i++) {
    SPI.transfer(data[i]);
  }
  
  digitalWrite(CS_PIN, HIGH);
  
  waitForReady();
  return true;
}

void readFlash(uint32_t address, uint8_t* buffer, uint16_t length) {
  digitalWrite(CS_PIN, LOW);
  SPI.transfer(CMD_READ_DATA);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);
  
  for (uint16_t i = 0; i < length; i++) {
    buffer[i] = SPI.transfer(0x00);
  }
  
  digitalWrite(CS_PIN, HIGH);
}

void writeEnable() {
  digitalWrite(CS_PIN, LOW);
  SPI.transfer(CMD_WRITE_ENABLE);
  digitalWrite(CS_PIN, HIGH);
  delayMicroseconds(10);
}

void waitForReady() {
  delay(5);
  uint8_t status;
  do {
    digitalWrite(CS_PIN, LOW);
    SPI.transfer(CMD_READ_STATUS);
    status = SPI.transfer(0x00);
    digitalWrite(CS_PIN, HIGH);
    delay(1);
  } while (status & 0x01);
}

void eraseSector(uint32_t address) {
  writeEnable();
  
  digitalWrite(CS_PIN, LOW);
  SPI.transfer(CMD_SECTOR_ERASE);
  SPI.transfer((address >> 16) & 0xFF);
  SPI.transfer((address >> 8) & 0xFF);
  SPI.transfer(address & 0xFF);
  digitalWrite(CS_PIN, HIGH);
  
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

void processCommand(String cmd, bool fromSerial) {
  cmd.trim();
  cmd.toUpperCase();
  
  if (cmd == "STATUS") {
    showStatus(fromSerial);
  } else if (cmd == "SEND") {
    // GUI command: SEND = Extract all data
    extractAllData(fromSerial);
  } else if (cmd == "DELETE") {
    // GUI command: DELETE = Erase all data
    eraseAllData(fromSerial);
  } else if (cmd == "MEMORY") {
    // GUI command: MEMORY = Show memory status
    showMemoryStatus(fromSerial);
  } else if (cmd == "VERIFY") {
    // GUI command: VERIFY = Verify data integrity
    verifyAllData(fromSerial);
  } else if (cmd == "EXTRACT_ALL") {
    extractAllData(fromSerial);
  } else if (cmd == "ERASE_ALL") {
    eraseAllData(fromSerial);
  } else if (cmd == "INFO") {
    showFlashInfo(fromSerial);
  } else if (cmd == "HELP") {
    displayCommands(fromSerial);
  }
}

void showStatus(bool fromSerial) {
  String s = "\n=== STATUS ===\n";
  s += "Records: " + String(totalRecords) + "\n";
  s += "Address: 0x" + String(currentAddress, HEX) + "\n";
  s += "Usage: " + String((currentAddress * 100) / FLASH_SIZE) + "%\n";
  s += "Full: " + String(memoryFull ? "YES" : "NO") + "\n";
  s += "==============\n";
  
  Serial.print(s);
  if (!fromSerial) modemSerial.print(s);
}

void showMemoryStatus(bool fromSerial) {
  String s = "\nMEMORY STATUS\n";
  s += "Total Records: " + String(totalRecords) + "\n";
  s += "Current Address: 0x" + String(currentAddress, HEX) + "\n";
  s += "Current Sector: " + String(currentSector) + "\n";
  s += "Memory Used: " + String((currentAddress * 100) / FLASH_SIZE) + "%\n";
  s += "Bytes Used: " + String(currentAddress) + " / " + String(FLASH_SIZE) + "\n";
  s += "Memory Full: " + String(memoryFull ? "YES" : "NO") + "\n";
  s += "Max Capacity: " + String(FLASH_SIZE / RECORD_SIZE) + " records\n";
  s += "Remaining: " + String((FLASH_SIZE - currentAddress) / RECORD_SIZE) + " records\n";
  s += "END STATUS\n";
  
  Serial.print(s);
  if (!fromSerial) modemSerial.print(s);
}

void verifyAllData(bool fromSerial) {
  String h = "\nVERIFICATION REPORT\n";
  Serial.print(h);
  if (!fromSerial) modemSerial.print(h);
  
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
      String err = "CORRUPT at 0x" + String(addr, HEX) + "\n";
      Serial.print(err);
      if (!fromSerial) modemSerial.print(err);
    }
  }
  
  String report = "Valid Records: " + String(validCount) + "\n";
  report += "Invalid Records: " + String(invalidCount) + "\n";
  report += "Empty Slots: " + String(emptyCount) + "\n";
  report += "Total Scanned: " + String(validCount + invalidCount + emptyCount) + "\n";
  
  if (invalidCount == 0) {
    report += "Status: ALL DATA OK\n";
  } else {
    report += "Status: DATA CORRUPTION DETECTED\n";
  }
  
  report += "END VERIFICATION\n";
  
  Serial.print(report);
  if (!fromSerial) modemSerial.print(report);
}

void extractAllData(bool fromSerial) {
  String h = "\nSTART OF FLASH DATA\n";
  Serial.print(h);
  if (!fromSerial) modemSerial.print(h);
  
  for (uint32_t addr = DATA_START_ADDR; addr < currentAddress; addr += RECORD_SIZE) {
    DataRecord rec;
    readFlash(addr, (uint8_t*)&rec, sizeof(DataRecord));
    
    if (validateRecord(&rec)) {
      String line = String(rec.year) + "-";
      if (rec.month < 10) line += "0";
      line += String(rec.month) + "-";
      if (rec.day < 10) line += "0";
      line += String(rec.day) + ",";
      if (rec.hour < 10) line += "0";
      line += String(rec.hour) + ":";
      if (rec.minute < 10) line += "0";
      line += String(rec.minute) + ":";
      if (rec.second < 10) line += "0";
      line += String(rec.second) + ",";
      line += String(rec.voltage, 3) + ",";
      line += String(rec.current, 3) + ",";
      line += String(rec.power, 3);
      
      Serial.println(line);
      if (!fromSerial) modemSerial.println(line);
    }
  }
  
  String f = "END OF FLASH DATA\n";
  Serial.print(f);
  if (!fromSerial) modemSerial.print(f);
}

void eraseAllData(bool fromSerial) {
  Serial.println("Erasing sectors 1-100...");
  if (!fromSerial) modemSerial.println("Erasing flash memory...");
  
  for (uint32_t s = 1; s <= 100; s++) {
    eraseSector(s * SECTOR_SIZE);
    if (s % 10 == 0) {
      Serial.print(s);
      Serial.println(" sectors done");
      if (!fromSerial) {
        modemSerial.print(s);
        modemSerial.println(" sectors done");
      }
    }
  }
  
  currentAddress = DATA_START_ADDR;
  currentSector = DATA_START_SECTOR;
  totalRecords = 0;
  memoryFull = false;
  
  Serial.println("Erase complete!");
  if (!fromSerial) modemSerial.println("Flash erased successfully!");
}

void showFlashInfo(bool fromSerial) {
  String i = "\n=== INFO ===\n";
  i += "Size: " + String(FLASH_SIZE / 1024) + "KB\n";
  i += "Sector: " + String(SECTOR_SIZE) + "B\n";
  i += "Record: " + String(RECORD_SIZE) + "B\n";
  i += "Max: " + String(FLASH_SIZE / RECORD_SIZE) + " records\n";
  i += "============\n";
  
  Serial.print(i);
  if (!fromSerial) modemSerial.print(i);
}

void displayCommands(bool fromSerial) {
  String c = "\n=== COMMANDS ===\n";
  c += "SEND - Extract all flash data\n";
  c += "DELETE - Erase all data\n";
  c += "MEMORY - Show memory status\n";
  c += "VERIFY - Verify data integrity\n";
  c += "STATUS - Show status\n";
  c += "INFO - Flash info\n";
  c += "HELP - This menu\n";
  c += "================\n";
  
  Serial.print(c);
  if (fromSerial) return;
  modemSerial.print(c);
}
