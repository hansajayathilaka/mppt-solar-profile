float sensorValue1  = 0;
float sensorValue2 = 0;
float voltageValue = 0;
float currentValue  = 0;
float Power_now = 0, Power_anc = 0, voltage_anc = 0;
float delta = 5;
float  pwm = 20;

float output_voltage=0;
void setup()
{
  Serial.begin(1200);
  cli();
  //Timer 2 in Fast PWM Mode
 TCCR2A = 0b10100011;
  TCCR2B = 0b00000001;
  TIMSK2 = 0b00000000;
  OCR2A  = 0b00000000;
  OCR2B  = 0b00000000;
  TCNT2  = 0b10000000;
  //Timer 1 in Fast PWM mode
  TCCR1A = 0b10100001;
  TCCR1B = 0b00001001;
  TIMSK1 = 0b00000000;
  OCR1A  = 0b00000000;
  OCR1B  = 0b00000000;
  sei();
  DDRD = 0b01101000;    
  DDRB = 0b00001110;   //Pin 9, 11
  
 
}

void  loop()
{
  read_current();
  voltageValue = analogRead(A1); 
  voltageValue=(voltageValue*5.0*11.0)/1023.0;
  Power_now = voltageValue * currentValue;

  output_voltage = analogRead(A0); 
  output_voltage=(output_voltage*5.0*34.0)/1023.0;

  Serial.print("IN_V:");
  Serial.print(voltageValue);
  Serial.print("  ");
  Serial.print("IN_I:");
  Serial.print(currentValue);
  Serial.print("   ");
  Serial.print("P:");
  Serial.print(Power_now);
  Serial.print("  ");
  Serial.print("D:");
  Serial.print(pwm);
  Serial.print("  ");
  Serial.print("OUT_V:");
  Serial.println(output_voltage);
  
  

  if (Power_now > Power_anc)
  { if (voltageValue > voltage_anc)
      pwm  = pwm - delta;
    else
      pwm = pwm + delta;
  }
  else
  {
    if (voltageValue > voltage_anc)
      pwm = pwm + delta;
    else
      pwm = pwm - delta;
  }

  if (Power_now==0)
  pwm=20; 

  Power_anc = Power_now;
  voltage_anc = voltageValue;
  if (pwm < 20)
    pwm = 20;
  if (pwm > 200)
    pwm = 200;

OCR1A =pwm;
 OCR2A =pwm;

delay(200);
}



void read_current()
{

for(int i=0; i<1000; i++){
currentValue = (currentValue + (5/1023.0*analogRead(A2)));
}
currentValue = currentValue/1000;
currentValue = abs((currentValue- 2.495) / 0.185);
if (currentValue < 0.05) {
    currentValue = 0;
  }
}


