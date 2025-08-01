import serial
import time
from expmonitor.classes.sensor import Sensor






class ArduinoADC_he1(Sensor):
    def __init__(self, descr, port='/dev/arduino_due', baudrate=115200, timeout=1, selected_variable='TI'):
        """
        Initialize the ArduinoADC class.

        Args:
            port (str): Serial port (e.g., '/dev/ttyUSB0').
            baudrate (int): Baud rate of the serial connection.
            timeout (int): Timeout for serial reading in seconds.
            selected_variable (str): Variable to extract (e.g., 'TI', 'TO', 'CMD', 'SETI', 'Saturation').
        """
           # Determine the unit based on the selected variable
        if selected_variable == 'CMD':
            unit = 'volt'
            sensor_type='voltage'
            self.descr = descr.replace(' ', '_').lower() + '_feedback_voltage'  # Multi-word
        elif selected_variable == 'Saturation':
            unit = 'Bool'
            sensor_type ='flag'
            self.descr = 'saturation_flag'
        else:
            unit = '°C'
            sensor_type = 'Thermocouple'
            self.descr = descr.replace(' ', '_').lower() + '_feedback_temp'  # Multi-word
            
        # General sensor setup :
        self.type = sensor_type
        self.unit = unit
        self.conversion_fctn = lambda t: t  # No conversion needed
        super().__init__(
            self.type, self.descr, self.unit, self.conversion_fctn, num_prec=1
            )


        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.selected_variable = selected_variable
        self.serial_connection = None

    def connect(self):
        """
        Establish a serial connection with the Arduino.
        """
        self.serial_connection = serial.Serial(self.port, self.baudrate, timeout=self.timeout)
        time.sleep(2)  # Allow time for the Arduino to initialize


    def rcv_vals(self):
        """
        Receive and return raw measurement values from the Arduino.

        Returns:
            str: Raw data string from the Arduino.
        """
        if not self.serial_connection or not self.serial_connection.is_open:
            raise RuntimeError("Serial connection is not open. Call connect() first.")

        # Read the Arduino's serial output
        return self.serial_connection.readline().decode('utf-8').strip()

    def measure(self, verbose=False, show_raw=False):
        """
        Override the measure method to process Arduino data.

        Args:
            verbose (bool): If True, print measurement details.
            show_raw (bool): If True, show raw data in output.

        Returns:
            float: Processed measurement value.
        """
        self.connect()
        try:
            raw_data = self.rcv_vals()
            print(raw_data)

            # Parse the raw data to extract the selected variable
            variables = {key.strip(): value.strip() for key, value in 
                         [item.split(':') for item in raw_data.split(';')]}
            raw_value = float(variables.get(self.selected_variable, 'NaN'))

            # Convert and process the raw value
            self.raw_vals = raw_value
            self.measurement = self._convert(raw_value)
            self.measurement = self._apply_num_prec(self.measurement)
            self.measurement = self._apply_format(self.measurement)

            print(f"measurement : {self.measurement}")

            if verbose:
                self._show(show_raw)
            return self.measurement
        finally:
            self.disconnect()
            
    def disconnect(self):
        """Close the serial connection."""
        if self.serial_connection:
            self.serial_connection.close()
            self.serial_connection = None


# Example usage
if __name__ == '__main__':
    # Specify the variable you want to extract (e.g., 'TI', 'TO', 'CMD', 'SETI', 'Saturation')
    selected_variable = 'TI'

    # Initialize the ArduinoADC instance
    arduino_adc = ArduinoADC_he1(port='/dev/arduino_due', baudrate=115200, selected_variable=selected_variable)

    try:
        # Connect to the Arduino
        arduino_adc.connect()

        # Read the selected variable
        value = arduino_adc.measure()
        print(f"Selected variable ({selected_variable}): {value} V")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        # Disconnect from the Arduino
        arduino_adc.disconnect()

