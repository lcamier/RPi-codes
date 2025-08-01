import os
import time
from influxdb import InfluxDBClient
import serial
import datetime
from utilities.database import Database

# Define parameters for serial connection
port = '/dev/source_power_supply'
baudrate = 9600
bytesize = 8
parity = 'N'
stopbits = 1
timeout = 1
END_CHAR = "\r\n"

# Thresholds
threshold_temperature = -100  # Threshold in °C
database = "helium1"  # Database used with the sensor


def emergency_stop():
    """Shutdown the source if the voltage is not already zero."""
    try:

        # open serial connection
        ser = serial.Serial(port, baudrate, bytesize=bytesize, parity=parity, stopbits=stopbits, timeout=timeout)

        # Check the current voltage
        cmd = ":MEAS:VOLT?"  # Commande pour mesurer la tension
        commande_scpi = cmd + END_CHAR
        ser.write(commande_scpi.encode())
        time.sleep(0.3)

        # Lire la réponse
        response = ser.read(ser.in_waiting).decode().strip()
        answers = response.split(END_CHAR)

        # Vérifier la réponse
        if len(answers) > 1:
            voltage = float(answers[1][0:2])
            print(f"Current voltage: {voltage:.2f} V")

            if voltage == 0.0:
                print("Voltage is already zero. No need to send ':VOLT OFF'.")

            elif voltage >= 1.8:
                print("#" * 25)
                print("!" * 25)
                print("SHUTTING DOWN THE SOURCE BECAUSE THE VOLTAGE IS TOO HIGH")
                cmd = ":VOLT OFF"
                commande_scpi = cmd + END_CHAR
                ser.write(commande_scpi.encode())
                time.sleep(0.1) 

            else:
                print("#" * 25)
                print("!" * 25)
                print("SHUTTING DOWN THE SOURCE")
                cmd = ":VOLT OFF"
                commande_scpi = cmd + END_CHAR
                ser.write(commande_scpi.encode())
                time.sleep(0.1)
        else:
            print("Unexpected response format from the source.")

        ser.close()

        print("#" * 25)
        print("!" * 25)

    except serial.SerialException as e:
        print(f"Serial communication error during shutdown: {e}")
    except ValueError as e:
        print(f"Error interpreting voltage value: {e}")
    except Exception as e:
        print(f"Unexpected error during emergency_stop: {e}")


def shutdown_or_not():
    """Check the source temperature to decide if shutdown is necessary."""
    try:
        client = InfluxDBClient(host='localhost', port=8086)
        client.switch_database(database)

        # Retrieve the latest temperature
        query = "SELECT last(value) FROM source_temp LIMIT 1"
        result = client.query(query)
        points = list(result.get_points())

        if points:
            current_temperature = points[0]['last']
            print(f'The current temperature of the source is: {current_temperature:.3g}°C (threshold: {threshold_temperature}°C)')
            if current_temperature > threshold_temperature:
                return True
            print('The temperature of the source has not reached the threshold.')
        else:
            print("No data found for the source temperature.")
        return False
    except Exception as e:
        print(f"Error querying InfluxDB or processing data: {e}")
        return False  # Default to no shutdown if an error occurs


def show_info_of_source():
    """Display information about the source."""
    try:
        ser = serial.Serial(port, baudrate, bytesize=bytesize, parity=parity, stopbits=stopbits, timeout=timeout)
        cmd = ":MEAS:VOLT?"
        commande_scpi = cmd + END_CHAR

        ser.write(commande_scpi.encode())
        time.sleep(0.3)

        response = ser.read(ser.in_waiting).decode().strip()
        answers = response.split(END_CHAR)

        db = Database()

        if len(answers) > 1:
            print(f"Source voltage: {answers[1]}")
            db.write(
                descr='high_voltage',
                unit="e3V",
                measurement=answers[1][0:2]
            )

        else:
            print("Unexpected response format from the source.")
        ser.close()
    except serial.SerialException as e:
        print(f"Serial communication error while retrieving source info: {e}")
    except Exception as e:
        print(f"Unexpected error during show_info_of_source: {e}")


def main():
    try:
        time.sleep(4)  # Delay if necessary
        show_info_of_source()
        if shutdown_or_not():
            emergency_stop()
    except KeyboardInterrupt:
        print("Execution interrupted by user.")
    except Exception as e:
        print(f"Unexpected error in main: {e}")


if __name__ == "__main__":
    main()
