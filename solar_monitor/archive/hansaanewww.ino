#include <Wire.h>
#include <INA226_WE.h>

// =============================================================================
// INA226 CONFIGURATION AND CALIBRATION SECTION
// =============================================================================

// INA226 I2C Address
#define INA226_ADDRESS 0x40

// INA226 Register addresses
#define INA226_REG_CONFIG     0x00
#define INA226_REG_SHUNT_V    0x01
#define INA226_REG_BUS_V      0x02
#define INA226_REG_POWER      0x03
#define INA226_REG_CURRENT    0x04
#define INA226_REG_CALIB      0x05

// Configuration values
#define INA226_CONFIG_DEFAULT 0x4127
#define INA226_SHUNT_RESISTOR 0.02    // 20 mOhm shunt resistor

// INA226_WE library object for enhanced accuracy settings
INA226_WE ina226 = INA226_WE(INA226_ADDRESS);

// LAYER 1: Hardware calibration constants (20mOhm, 10A range)
const float HARDWARE_SHUNT_RESISTANCE = 0.015;  // 20 mOhm
const float HARDWARE_MAX_CURRENT = 10.0;       // 10A max
const uint16_t CALIBRATION_REGISTER = 839;     // Calculated for 20mOhm, 10A

// LAYER 2: Curve fitting calibration from Fluke measurements
const float VOLTAGE_OFFSET = 0.013;      // V calibration offset
const float VOLTAGE_DIVISOR = 1.0081;    // V calibration divisor
const float CURRENT_OFFSET = 0.4086;     // I calibration offset (mA)
const float CURRENT_DIVISOR = 2.0794;    // I calibration divisor
const bool CURVE_FITTING = true;         // Enable/disable curve fitting layer

// =============================================================================
// MPPT ALGORITHM PARAMETERS
// =============================================================================

// MPPT control variables
float duty_cycle = 45.0;        // Current duty cycle percentage
float previous_power = 0;        // Previous power reading
float previous_voltage = 0;      // Previous voltage reading
float current_voltage = 0;       // Current voltage reading
float current_power = 0;         // Current power reading
float min_power_change = 0.1;    // Minimum power change to activate mppt; default: 50

// MPPT algorithm parameters
float delta = 1.0;               // Base step size for duty cycle changes
float min_duty = 0.0;           // Minimum useful duty cycle
float max_duty = 60.0;           // Maximum useful duty cycle
float min_power = 100;           // Minimum power threshold (mW)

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
// DUAL-LAYER CALIBRATION FUNCTIONS
// =============================================================================

bool initINA226_Enhanced() {
  // Initialize INA226 with enhanced accuracy settings
  if (ina226.init()) {
    // LAYER 1: Configure INA226 hardware settings
    ina226.setAverage(AVERAGE_16);           // 16x averaging for accuracy
    ina226.setConversionTime(CONV_TIME_588); // 588µs conversion time
    ina226.setResistorRange(HARDWARE_SHUNT_RESISTANCE, HARDWARE_MAX_CURRENT);
    
    Serial.println("INA226: Dual-layer calibration initialized");
    Serial.print("Layer 1 - Hardware: "); 
    Serial.print(HARDWARE_SHUNT_RESISTANCE * 1000, 1); 
    Serial.print(" mOhm, "); 
    Serial.print(HARDWARE_MAX_CURRENT, 1); 
    Serial.println("A max");
    Serial.println("Layer 2 - Curve fitting calibration active");
    Serial.print("  Voltage: (reading + "); Serial.print(VOLTAGE_OFFSET, 6);
    Serial.print(") / "); Serial.println(VOLTAGE_DIVISOR, 6);
    Serial.print("  Current: (reading + "); Serial.print(CURRENT_OFFSET, 4);
    Serial.print(") / "); Serial.println(CURRENT_DIVISOR, 4);
    Serial.println();
    
    ina226.waitUntilConversionCompleted();
    return true;
  }
  return false;
}

float getCalibratedVoltage() {
  ina226.waitUntilConversionCompleted();
  float v_raw = ina226.getBusVoltage_V();
  if (CURVE_FITTING == false) {
    return v_raw;  // Voltage calibration disabled for now
  } else {
    // Apply LAYER 2: Curve fitting calibration
    return (v_raw + VOLTAGE_OFFSET) / VOLTAGE_DIVISOR;
  }
}

float getCalibratedCurrent() {
  ina226.waitUntilConversionCompleted();
  float i_raw = ina226.getCurrent_mA();
  if (CURVE_FITTING == false) {
    return i_raw;  // Current calibration disabled for now
  } else {
    // Apply LAYER 2: Curve fitting calibration
    return (i_raw + CURRENT_OFFSET) / CURRENT_DIVISOR;
  }
}

float getCalibratedPower() {
  // Calculate power from calibrated voltage and current
  float v_cal = getCalibratedVoltage();
  float i_cal = getCalibratedCurrent();
  return v_cal * i_cal;
}

// =============================================================================
// MPPT ALGORITHM FUNCTIONS
// =============================================================================

void initializeMPPTParameters() {
  duty_cycle = 45.0;     // Start in middle of useful range
  delta = 1.0;           // Base step size
  min_duty = 0.0;       // Based on sweep data
  max_duty = 60.0;       // Based on sweep data
  min_power = 1;       // 100mW minimum threshold
  previous_power = 0;
  previous_voltage = 0;
}

void performStartupSweep() {
  Serial.println("Performing MPPT startup sweep...");
  float best_power = 0;
  float best_duty = duty_cycle;
  
  // Quick sweep from min to max to find approximate MPP
  for (float test_duty = min_duty; test_duty <= max_duty; test_duty += 3.0) {
    setDutyCycle(test_duty);
    delay(200);  // Allow settling time
    
    float test_voltage = getCalibratedVoltage();
    float test_current = getCalibratedCurrent();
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
  current_voltage = getCalibratedVoltage();
  float current_current = getCalibratedCurrent();
  current_power = current_voltage * current_current;
  
  // Check if we have valid power reading
  if (current_power <= min_power) {
    duty_cycle = 0.0;  // Reset to middle range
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
  if (abs(power_change) > 500) {      // Far from MPP
    step_size = 2.0;
  } else if (abs(power_change) > 200) { // Medium distance
    step_size = 1.0;
  } else {                            // Close to MPP
    step_size = 0.5;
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
  Wire.begin();
  
  Serial.println("===========================================");
  Serial.println("    MPPT Controller with Dual-Layer INA226 Calibration");
  Serial.println("    Pure P&O Algorithm - No Startup Sweep");
  Serial.println("===========================================");
  
  // Initialize PWM
  setupPWM();
  Serial.println("25kHz PWM initialized on pin 9");
  
  // Initialize INA226 with dual-layer calibration
  if (initINA226_Enhanced()) {
    Serial.println("INA226 dual-layer calibration ready");
  } else {
    Serial.println("ERROR: INA226 initialization failed!");
    Serial.println("Check wiring and I2C address");
    while(1);  // Stop execution
  }
  
  // Initialize MPPT parameters
  initializeMPPTParameters();
  
  // Perform startup sweep to find approximate MPP
  delay(1000);  // Allow system to settle
  performStartupSweep();
  
  Serial.println("MPPT tracking started...");
  Serial.println("Format: V | I | P | D | ΔP | Status");
  Serial.println("===========================================");
}

void loop() {
  // Run MPPT algorithm
  mppt_perturb_observe();
  
  // Wait between MPPT iterations
  delay(1000);  // 1 second between tracking steps
  
  // Optional: Add watchdog timer reset here if needed
}

// =============================================================================
// UTILITY FUNCTIONS FOR DEBUGGING
// =============================================================================

void printSystemStatus() {
  Serial.println("\n--- MPPT System Status ---");
  Serial.print("Voltage: "); Serial.print(getCalibratedVoltage(), 3); Serial.println(" V");
  Serial.print("Current: "); Serial.print(getCalibratedCurrent(), 2); Serial.println(" mA");
  Serial.print("Power: "); Serial.print(getCalibratedPower(), 2); Serial.println(" mW");
  Serial.print("Duty Cycle: "); Serial.print(duty_cycle, 2); Serial.println(" %");
  Serial.print("Operating Range: "); Serial.print(min_duty, 1); 
  Serial.print("% to "); Serial.print(max_duty, 1); Serial.println("%");
  Serial.println("-------------------------\n");
}