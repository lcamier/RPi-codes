#include <Adafruit_MAX31865.h> // Adafruit library
#include <DueTimer.h>
#include <math.h>

// Loop time step in seconds: this varibale is the time between measurements
#define TIME_STEP_LOOP 2

float time_since_start = 0; // s

/*
   Support for both PT100 sensors
   We call the temperature(PT100_RNOMINAL,MAX31865_RREF) method to read the values
   The arguments are the pin numbers of the I2C buses.
*/

// MAX31865 is a resistance-to-digital converter optimized for platinum resistance temperature detectors (RTDs).

#define MAX31865_RREF 430.0 // value of the reference resistor
#define PT100_RNOMINAL 100.0 // resistance of the RTD at 0°C

// creating MAX31865 objects; ( i , j , m , k) are the pins to connect. These pins connect to (CS,SDI,SDO,CLK) of the adafruit module
Adafruit_MAX31865 rtdairsock = Adafruit_MAX31865(30,31,32,33); // create object for temperature sensor near AC 
Adafruit_MAX31865 rtdfinal = Adafruit_MAX31865(50,51,52,53); // create object for temperature sensor near science table

/*
   Using the Arduino Due DAC to control the 0-10V servo motor
*/

// Maximum voltage of DAC + amplifier (depends on the gain of the external amplifier)
#define VOLTAGE_AT_MAX_DAC 10.8 // V

// Function: writes voltage value to motor to make it move.
bool write_DAC_valve (float servo_voltage) {
  bool saturated = false; // false if motor is not fully opened or closed

  // If valve is fully opened
  if (servo_voltage >= 10.0){
    servo_voltage = 10.0;
    saturated = true;
  }

  // If valve is fully closed
  else if (servo_voltage <= 0.0) {
    servo_voltage = 0.0;
    saturated = true;
  }

  // write analog voltage value to motor
  // to tranfrom from digital to analog voltage the rule is: V_analog = (V_digital/VOLTAGE_AT_MAX_DAC) * 4095 since we'll be using 12-bit resolution
  analogWrite(DAC1, (int)( servo_voltage / VOLTAGE_AT_MAX_DAC * 4095 )); // on the board the output is DAC1 (names are different)

  // If valve is not fully closed or opened, return false
  return saturated;
}

/*
   The 1st stage designates the inner regulation loop
   Regulates the temperature at the AC
   All variables and functions are preceded by pr.

   The 2nd stage designates the outer regulation loop
   Regulates the temperature on the science table
   All variables and functions are preceded by de.
   Here we define the operating point for air sock (AC) temperature
*/

#define ERROR_DELTA_HIST_SIZE 40 // number of bins of histogramm

// regulation loop for the temperature on the AC
namespace InnerLoop {
  float setpoint = 18.0; // °C socks
  float measurement_accumulator = 0;
  unsigned int measurement_accumulated_samples = 0;
  float measurement; // feedback, °C

  float error = 0; // °C
  float error_int = 0; // s·°C
  float error_delta_hist[ERROR_DELTA_HIST_SIZE]; // buffer storing consecutive deltas of the error, for error_deriv to be an average over ERROR_DELTA_HIST_SIZE steps
  float error_deriv = 0; // °C/s

  // PID coeffs (parallel structure + global gain)
  const float Kg = -1/1.34; // 1/°C
//  const float Kp = 3;
//  const float Ti = 250; // s
//  const float Td = 100; // s
  const float Kp = 2.5;
  const float Ti = 180; // s
  const float Td = 60; // s

  // Valve operating point
  float oppoint_valve = 0.5; // V

  // function that attempts to linearize the response of the valve
  float cmd_to_valve_servo_voltage (float cmd) {
    constexpr float a = 0.5; // V
    constexpr float expon = 2.0;
    return a * powf(max( 0.f, powf(oppoint_valve/a, 1/expon) + cmd ), expon);
  }
  
  // voltage to open or close valve
  float cmd_valve; // V  
}

// regulation loop for the temperature on the science table
namespace OuterLoop {
  // °C temperature setpoint on the science table
  // float setpoint = 22.0; // Winter time
  float setpoint = 23.5; // Summer time
  
  float measurement_accumulator = 0;
  unsigned int measurement_accumulated_samples = 0;
  float measurement; // feedback, °C

  float error = 0; // °C
  float error_int = 0; // s·°C
  float error_delta_hist[ERROR_DELTA_HIST_SIZE]; // buffer storing consecutive deltas of the error
  float error_deriv = 0; // °C/s

  // PID coeffs (parallel structure)
  const float Kp = /*0.8*/1;
  const float Ti = /*150*/200; // s
  const float Td = /*50*/35; // s
  // implicit global gain of -1 °C_int/°C_out

  // Operating point for air sock (AC) temperature.
  // In practise this corresponds to the initial setpoint of the inner loop, since the outer loop PID will change this value.
  float oppoint_inner_setpoint = 20.5; //°C
}

// function to compute error
float compute_average_error_delta (const float* error_delta_hist) {
  float sum = 0; 
  for (unsigned short i = 0; i < ERROR_DELTA_HIST_SIZE; i++) 
     sum += error_delta_hist[i];
  return sum / ERROR_DELTA_HIST_SIZE;
}

// error_delta_hist are used as circular buffers, error_delta_hist_current_position is the index
unsigned short error_delta_hist_current_position = 0;

/*
 * Loop timer
 */

// create DueTimer object
DueTimer loop_timer = DueTimer(6); // let's use timer 6 because why not

volatile bool do_time_step = false; // flag which is raised each TIME_STEP_LOOP seconds

// === Water flow sensor YF-B5 === 
volatile int pulseCount = 0;        // count pulses from the flow sensor
float flowRate_Lmin = 0.0;          // flow rate in L/min
unsigned long lastFlowCalc = 0;     // last time the flow rate was calculated
const byte flowSensorPin = 44;      // pin connected to the flow sensor

void countPulse() {
  pulseCount++;
}


void interrupt_handler () {
  do_time_step = true;
}

/*
   Initialization
*/

void setup() {
  // initialization of the two sensors, in 4-wire mode 
  rtdairsock.begin(MAX31865_4WIRE);
  rtdfinal.begin(MAX31865_4WIRE);

  // resolution used for the DAC
  analogWriteResolution(12); // the resolution is set to 12-bit resolution

  pinMode(flowSensorPin, INPUT_PULLUP);  // set the flow sensor pin as input with pull-up resistor
  attachInterrupt(digitalPinToInterrupt(flowSensorPin), countPulse, RISING);  // attach an interrupt to the flow sensor pin to count pulses on rising edge


  // serial port used to write the log
  //Serial.begin(115200); // sets baud rate at 115200 (* According to Arduino due datasheet the maximum is 115200 *); send data through the USB Programming port 

  SerialUSB.begin(115200);      // Send data through the USB Native port 
  while(!SerialUSB);           // Wait until connection is established

  // set error equal to zero at the beginning
  for (unsigned short i = 0; i < ERROR_DELTA_HIST_SIZE; i++) {
    InnerLoop::error_delta_hist[i] = 0;
    OuterLoop::error_delta_hist[i] = 0;
  }

  // set up the loop timer
  loop_timer.attachInterrupt(interrupt_handler); // Attach a interrupt (callback function) for the timer of the object. 
  
  // When a time = TIME_STEP_LOOP has passed loop_timer executes interrupt_handler() and sets do_time_step = true and we stop taking measurements
  loop_timer.setFrequency(1.0/TIME_STEP_LOOP); // Set the timer frequency
  loop_timer.start(); // Start the timer
}


/*
   Control loops. loop() is the main function
*/

void loop() {

  bool SatFlag;
  
  /*** Accumulation of measurements during dead time to improve resolution ***/
  while (not do_time_step) {
    // loop will be stopped by the timer
    
    uint8_t fault;
    float temp;

    // reading inner loop temperature and check for fault
    temp = rtdairsock.temperature(PT100_RNOMINAL,MAX31865_RREF); // read temperature in AC sensor
    fault = rtdairsock.readFault();

    // if no error occurs add measurement
    if (not fault) {
      InnerLoop::measurement_accumulator += temp;
      InnerLoop::measurement_accumulated_samples++;
    }

    // reading outer loop temperature and check for fault
    temp = rtdfinal.temperature(PT100_RNOMINAL,MAX31865_RREF); // read temperature in science table
    fault = rtdfinal.readFault();

    // if no error occurs add measurement
    if (not fault) {
      OuterLoop::measurement_accumulator += temp;
      OuterLoop::measurement_accumulated_samples++;
    }
    delay(10); // ms
  }
  
  /*** Internal stage ***/

  {
    // Working inside inner loop (AC)
    using namespace InnerLoop;

    measurement = measurement_accumulator / measurement_accumulated_samples; // calculate average using acumulated measurements
    measurement_accumulator = 0; // reset the accumulator
    measurement_accumulated_samples = 0; // reset number of samples
    
    float last_error = error;
    error = setpoint - measurement; // calculate the difference in temperature ( which is the error )

    float last_error_int = error_int;
    error_int += error * TIME_STEP_LOOP; // integrate the error over time
    
    error_delta_hist[error_delta_hist_current_position] = error - last_error; // store fluctuations in error over time
    error_deriv = compute_average_error_delta(error_delta_hist) / TIME_STEP_LOOP; // calculate the change in fluctuation need to determine the drift

    // summation of P, I, D and computation of command voltage
    float cmd = Kg * ( Kp * error + 1/Ti * error_int + Td * error_deriv );
    cmd_valve = cmd_to_valve_servo_voltage(cmd);

    // smooth startup to avoid a dramatic change of temperature when the loops are started
    // Basically in the begining sets the voltage of the valve to the operating value
    float r = time_since_start / (Ti / 2.);
    if (r < 1)
      cmd_valve = r * cmd_valve + (1-r) * oppoint_valve; // calculate voltage for valve

    // write value to motor output to make it move
    bool saturated = write_DAC_valve( cmd_valve );
    SatFlag = saturated;

    // integration stops if the valve is fully open or closed
    if (saturated){
      error_int = last_error_int;}
  }

  /*** External stage ***/

  {
    // Working inside outer loop (science table)
    using namespace OuterLoop;

    measurement = measurement_accumulator / measurement_accumulated_samples; // calculate average using acumulated measurements
    measurement_accumulator = 0; // reset the accumulator
    measurement_accumulated_samples = 0;

    float last_error = error;
    error = setpoint - measurement; // calculate the difference in temperature ( which is the error )

    float last_error_int = error_int;
    error_int += error * TIME_STEP_LOOP; // integrate the error over time

    error_delta_hist[error_delta_hist_current_position] = error - last_error;
    error_deriv = compute_average_error_delta(error_delta_hist) / TIME_STEP_LOOP; // calculate the change in fluctuation need to determine the drift

    // summation of P, I, D and computation of command voltage
    float cmd = Kp * error + 1/Ti * error_int + Td * error_deriv;
    
    // Correct AC setpoint
    InnerLoop::setpoint = oppoint_inner_setpoint + cmd;

    // stopping the integration if the set temperature is not reasonable
    if (InnerLoop::setpoint > OuterLoop::setpoint) {
      InnerLoop::setpoint = OuterLoop::setpoint;
      error_int = last_error_int;
    }
    else if (InnerLoop::setpoint < 17) {
      InnerLoop::setpoint = 17;
      error_int = last_error_int;
    }
  }

  error_delta_hist_current_position = (error_delta_hist_current_position + 1) % ERROR_DELTA_HIST_SIZE;

  /*** Logging the temperatures and setpoints ***/

  String pt_tsock = "TI:" + String(InnerLoop::measurement, 3);
  String pt_ttable = "TO:" + String(OuterLoop::measurement, 3);
  String pt_cmd = "CMD:" + String(InnerLoop::cmd_valve, 3);
  if (InnerLoop::cmd_valve > 10.0)
  {
    pt_cmd = "CMD:" + String(10.0);
  }
  else if (InnerLoop::cmd_valve < 0.0)
  {
    pt_cmd = "CMD:" + String(0.0);
  }
  String pt_consigne = "SETI:" + String(InnerLoop::setpoint, 3);
  String sat = "Saturation:" + String(SatFlag);

  noInterrupts();
  int pulses = pulseCount;
  pulseCount = 0;
  interrupts();

  flowRate_Lmin = pulses / (6.6 * TIME_STEP_LOOP); // car TIME_STEP_LOOP = 2 s

  String pt_flow = "FLOW:" + String(flowRate_Lmin, 2);  // Flow rate in L/min

  SerialUSB.println(pt_tsock + " ; " + pt_ttable + " ; " + pt_cmd + " ; " + pt_consigne + " ; " + sat + " ; " + pt_flow); 

  time_since_start += TIME_STEP_LOOP;
  do_time_step = false; // reset the flag
}
