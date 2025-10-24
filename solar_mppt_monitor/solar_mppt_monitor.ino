#include <SPI.h>
#include "INA229.h"

// =============================================================================
// INA229 CONFIGURATION SECTION
// =============================================================================

// INA229 SPI Configuration
// CS pin for INA229 (adjust based on your wiring)
#define INA229_CS_PIN 10

// INA229 library object using hardware SPI
INA229 ina229(INA229_CS_PIN, &SPI);

// Hardware calibration constants
const float HARDWARE_SHUNT_RESISTANCE = 0.01;  // 10 mOhm shunt resistor
const float HARDWARE_MAX_CURRENT = 2.5;        // 2.5A max current

// =============================================================================
// MPPT ALGORITHM PARAMETERS
// =============================================================================

// MPPT control variables
float duty_cycle = 45.0;         // Current duty cycle percentage
float previous_power = 0;        // Previous power reading
float previous_voltage = 0;      // Previous voltage reading
float current_voltage = 0;       // Current voltage reading
float current_power = 0;         // Current power reading
float min_power_change = 0.1;    // Minimum power change to activate mppt; default: 50

// MPPT algorithm parameters
float delta = 1.0;               // Base step size for duty cycle changes
float min_duty = 0.0;            // Minimum useful duty cycle
float max_duty = 60.0;           // Maximum useful duty cycle
float min_power = 0;             // Minimum power threshold (mW)
  
int dynamic_step_size = false; // Enable adaptive step size based on distance from MPP
int loop_delay_ms = 1000;      // Delay between MPPT iterations

// Startup sweep timer
bool enable_periodic_sweep = true;         // Enable/disable periodic sweep
unsigned long last_sweep_time = 0;
const unsigned long sweep_interval = 60000; // 1 minute in milliseconds

// PWM Configuration for 25kHz
void setupPWM() {
  // Set pin 9 as output
  pinMode(9, OUTPUT);
  
  // Configure Timer1 for 25kHz PWM on pin 9 (Arduino Uno)
  TCCR1A = (1 << COM1A1) | (1 << WGM11);
  TCCR1B = (1 << WGM13) | (1 << WGM12) | (1 << CS10);
  
  // Set TOP value for 25kHz frequency
  ICR1 = 639; // TOP value (640 counts total, 0-639)
  
  // Initialize to starting duty cycle
  setDutyCycle(duty_cycle);
}

void setDutyCycle(float duty_percent) {
  // Constrain duty cycle to valid range
  if (duty_percent < 0) duty_percent = 0;
  if (duty_percent > 100) duty_percent = 100;
  
  // Calculate OCR1A value for the duty cycle percentage
  unsigned int ocr_value = ((unsigned long)duty_percent * 639UL) / 100UL;
  if (ocr_value > 639) ocr_value = 639;
  
  OCR1A = ocr_value;
  duty_cycle = duty_percent;
}

// =============================================================================
// INA229 INITIALIZATION FUNCTIONS
// =============================================================================

bool initINA229() {
  // Initialize SPI
  SPI.begin();

  // Initialize INA229
  if (ina229.begin()) {
    // Configure INA229 hardware settings
    ina229.setADCRange(true);
    ina229.setMaxCurrentShunt(HARDWARE_MAX_CURRENT, HARDWARE_SHUNT_RESISTANCE);
    Serial.println("INA229: Initialized successfully");
    Serial.print("Hardware: ");
    Serial.print(HARDWARE_SHUNT_RESISTANCE * 1000, 1);
    Serial.print(" mOhm, ");
    Serial.print(HARDWARE_MAX_CURRENT, 1);
    Serial.println("A max");
    Serial.println();

    return true;
  }
  return false;
}

float getVoltage() {
  return ina229.getBusVoltage();
}

float getCurrent() {
  return ina229.getMilliAmpere();
}

float getPower() {
  return ina229.getMilliWatt();
}

// =============================================================================
// MPPT ALGORITHM FUNCTIONS
// =============================================================================

void initializeMPPTParameters() {
  duty_cycle = 45.0;     // Start in middle of useful range
  previous_power = 0;
  previous_voltage = 0;
}

void performStartupSweep() {
  Serial.println("Performing MPPT startup sweep...");
  float best_power = 0;
  float best_duty = duty_cycle;
  
  // Quick sweep from min to max to find approximate MPP
  for (float test_duty = min_duty; test_duty <= max_duty; test_duty += 5.0) {
    setDutyCycle(test_duty);
    delay(500);  // Allow settling time
    
    float test_voltage = getVoltage();
    float test_current = getCurrent();
    float test_power = test_voltage * test_current;
    
    Serial.print("Sweep - V: "); Serial.print(test_voltage, 2); Serial.print("V | ");
    Serial.print("I: "); Serial.print(test_current, 1); Serial.print("mA | ");
    Serial.print("P: "); Serial.print(test_power, 1); Serial.print("mW | ");
    Serial.print("D: "); Serial.print(test_duty, 1); Serial.println("%");
    
    if (test_power > best_power) {
      best_power = test_power;
      best_duty = test_duty;
    }
  }
  
  duty_cycle = best_duty;
  setDutyCycle(duty_cycle);
  
  Serial.print("Startup complete - Best D: "); Serial.print(best_duty, 1);
  Serial.print("% | P: "); Serial.print(best_power, 1); Serial.println("mW");
  Serial.println("Starting P&O tracking...");
}
void mppt_perturb_observe() {
  String status = "TRACKING";
  
  // Get calibrated readings using dual-layer calibration
  current_voltage = getVoltage();
  float current_current = getCurrent();
  current_power = current_voltage * current_current;

  // Check if we have valid power reading
  if (current_power <= min_power) {
    duty_cycle = 0.0;
    setDutyCycle(duty_cycle);
    status = "NO_POWER";
    previous_power = current_power;
    previous_voltage = current_voltage;
    
    Serial.print("V: "); Serial.print(current_voltage, 2); Serial.print("V | ");
    Serial.print("I: "); Serial.print(current_current, 1); Serial.print("mA | ");
    Serial.print("P: "); Serial.print(current_power, 1); Serial.print("mW | ");
    Serial.print("Status: "); Serial.println(status);
    return;
  }

  // First iteration - just store values
  if (previous_power == 0) {
    previous_power = current_power;
    previous_voltage = current_voltage;
    Serial.print("V: "); Serial.print(current_voltage, 2); Serial.print("V | ");
    Serial.print("I: "); Serial.print(current_current, 1); Serial.print("mA | ");
    Serial.print("P: "); Serial.print(current_power, 1); Serial.print("mW | ");
    Serial.print("D: "); Serial.print(duty_cycle, 1); Serial.print("% | ");
    Serial.println("Status: INIT");
    return;
  }

  // Calculate changes
  float power_change = current_power - previous_power;
  float voltage_change = current_voltage - previous_voltage;

  if (abs(power_change) < min_power_change) {
      status = "MPP_FOUND";
      Serial.print("V: "); Serial.print(current_voltage, 2); Serial.print("V | ");
      Serial.print("I: "); Serial.print(current_current, 1); Serial.print("mA | ");
      Serial.print("P: "); Serial.print(current_power, 1); Serial.print("mW | ");
      Serial.print("D: "); Serial.print(duty_cycle, 1); Serial.print("% | ");
      Serial.print("Status: "); Serial.println(status);
      return;
  }

  // MPPT P&O Logic for Buck Converter
  bool should_increase_duty = false;

  if (power_change > 0) {
    // Power increased with last step
    if (voltage_change < 0) {
      // Voltage decreased (duty increased) and power increased
      should_increase_duty = true;
      status = "P+V-→INC";
    } else {
      // Voltage increased (duty decreased) and power increased
      should_increase_duty = false;
      status = "P+V+→DEC";
    }
  } else {
    // Power decreased with last step
    if (voltage_change < 0) {
      // Voltage decreased (duty increased) and power decreased
      should_increase_duty = false;
      status = "P-V-→DEC";
    } else {
      // Voltage increased (duty decreased) and power decreased
      should_increase_duty = true;
      status = "P-V+→INC";
    }
  }

  // Adaptive step size based on distance from MPP
  float step_size = delta;
  if (dynamic_step_size) {
    if (abs(power_change) > 500) {      // Far from MPP
      step_size *= 2;
    } else if (abs(power_change) > 200) { // Medium distance
      step_size *= 1;
    } else {                            // Close to MPP
      step_size *= 0.5;
    }
  }

  // Apply the perturbation
  if (should_increase_duty) {
    duty_cycle += step_size;
  } else {
    duty_cycle -= step_size;
  }

  // Limit duty cycle to valid range
  if (duty_cycle < min_duty) {
    duty_cycle = min_duty;
    status += "_MIN";
  }
  if (duty_cycle > max_duty) {
    duty_cycle = max_duty;
    status += "_MAX";
  }
  
  // Apply new duty cycle
  setDutyCycle(duty_cycle);
  
  // Print detailed status with delta values and comprehensive measurements
  Serial.print("ΔP: "); Serial.print(power_change, 1);
  Serial.print("mW, ΔV: "); Serial.print(voltage_change, 3);
  Serial.print("V → "); Serial.print(status);
  Serial.print(" → D: "); Serial.print(duty_cycle, 1);
  Serial.print("% | V: "); Serial.print(current_voltage, 2);
  Serial.print("V | I: "); Serial.print(current_current, 1);
  Serial.print("mA | P: "); Serial.print(current_power, 1);
  Serial.println("mW");
  
  // Update previous values for next iteration
  previous_power = current_power;
  previous_voltage = current_voltage;
}

// =============================================================================
// MAIN SETUP AND LOOP
// =============================================================================

void setup() {
  Serial.begin(115200);

  Serial.println("===========================================");
  Serial.println("    MPPT Controller with INA229");
  Serial.println("    P&O Algorithm with Startup Sweep");
  Serial.println("===========================================");

  // Initialize PWM
  setupPWM();
  Serial.println("25kHz PWM initialized on pin 9");

  // Initialize INA229
  if (initINA229()) {
    Serial.println("INA229 ready");
  } else {
    Serial.println("ERROR: INA229 initialization failed!");
    Serial.println("Check wiring and SPI connections");
    while(1);  // Stop execution
  }
  
  // Initialize MPPT parameters
  initializeMPPTParameters();
  
  // Perform startup sweep to find approximate MPP
  delay(1000);  // Allow system to settle
  performStartupSweep();
  last_sweep_time = millis(); // Initialize timer after first sweep

  Serial.println("MPPT tracking started...");
  Serial.println("Format: V | I | P | D | ΔP | Status");
  Serial.println("===========================================");
}

void loop() {
  // Check if periodic sweep is enabled and if it's time to perform it
  if (enable_periodic_sweep) {
    unsigned long current_time = millis();
    if (current_time - last_sweep_time >= sweep_interval) {
      performStartupSweep();
      last_sweep_time = current_time;
    }
  }

  // Run MPPT algorithm
  mppt_perturb_observe();

  // Wait between MPPT iterations
  delay(loop_delay_ms);  // 1 second between tracking steps

  // Optional: Add watchdog timer reset here if needed
}

// =============================================================================
// UTILITY FUNCTIONS FOR DEBUGGING
// =============================================================================

void printSystemStatus() {
  Serial.println("\n--- MPPT System Status ---");
  Serial.print("Voltage: "); Serial.print(getVoltage(), 3); Serial.println(" V");
  Serial.print("Current: "); Serial.print(getCurrent(), 2); Serial.println(" mA");
  Serial.print("Power: "); Serial.print(getPower(), 2); Serial.println(" mW");
  Serial.print("Duty Cycle: "); Serial.print(duty_cycle, 2); Serial.println(" %");
  Serial.print("Operating Range: "); Serial.print(min_duty, 1); 
  Serial.print("% to "); Serial.print(max_duty, 1); Serial.println("%");
  Serial.println("-------------------------\n");
}