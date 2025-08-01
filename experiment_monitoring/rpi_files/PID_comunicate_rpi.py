from serial.tools import list_ports
import serial
import time
from datetime import timedelta , datetime
import numpy as np
import scipy.optimize as sp


def main():
    
    # Run this code if you do not know which port the arduino is connected to    
    """
    ports = list_ports.comports()
    for port in ports: print(port)

    return 0
    """
    
    # Open/create CSV file 
    # f = open("data_0731.csv","a",newline='') # open file
    # f = open("data_0911.csv","a",newline='') # open file
    # f.write("time , AC temperature (ºC) , Science table temperature (ºC) , Valve voltage (V) , AC setpoint (ºC) , Saturation\n")
    
    # Get serial ports and print them
    # print("##"*30)
    # print("Available serial ports are")
    # ports = list_ports.comports()
    # for port in ports: 
    #     print(port)
    # print("##"*30)
    # print("Trying to connect to Arduino device...")
    
    # Open the serial com to which the arduino is connected.
    # the serial.Serial resets the arduino and initializes the process. 
    # We set the baud rate to 115200. It must be the same as the baud rate set in the arduino
    # timeout is the time the arduino waits if nothing happens. After this it returns something on the buffer to avoid infinite loop
    arduino = serial.Serial('/dev/arduino_due', 115200 , timeout = 1)
    
    """ Just a reminder: to comunicate with the arduino through here, 
    you must close the Serial monitor of the arduino IDE. 
    You cannot comunicate through both at the same time """
    print("we pass last line")
    # # Toggle DTR to reset the Arduino
    arduino.setDTR(False)
    time.sleep(1)
    arduino.flushInput()
    arduino.setDTR(True)
    print("we will acquire data")
    # wait for arduino to initialize
    time.sleep(6) # just to be safe we wait 6 seconds

    # record start time in seconds
    starttime = time.perf_counter()

    while True:

    	# if there's data on the serial we read it
    	if arduino.inWaiting() > 0:

    		# Collect data from arduino as it is available and process it
    		sentence = readData(arduino)

    		# get current time
    		currentTime = time.perf_counter()
    		
    		now = datetime.now() # current date and time
    		date_time = now.strftime("%m/%d/%Y // %H:%M:%S")

    		# get current time in seconds
    		tempo = currentTime - starttime


    		# get current time in h:m:s format
    		timestamp = str(timedelta(seconds = tempo))

    		print(date_time + " , " + sentence )

    		# write data to file
    		# f.write(date_time + " , " + sentence+"\n")
    			
    	else:
    		#print("no data from arduino")
            pass


    # close CSV file
    f.close()
  
# auxiliar function to read and process data from the arduino
# The input is the arduino object 
def readData(arduino):

	# Read the line. The output is binary
	s_bytes = arduino.readline()

	# decode binary
	decoded_bytes = s_bytes.decode("utf-8").strip('\r\n')

	# data format defined by us in the arduino;
	# in this case the data format is decoded_bytes = "TI:18.865 ; TO:18.848 ; CMD:0.000 ; SETI:22.000 ; PyFlag: 1" 
	# you can check data format using:
	# print(decoded_bytes)

	# split entries
	sentence = decoded_bytes.split(";")

	# get values
	TI = sentence[0].replace(" ", "").split(":")[1] # inner loop (AC) temperature (ºC)
	TO = sentence[1].replace(" ", "").split(":")[1] # outter loop (science table) temperature (ºC)
	CMD = sentence[2].replace(" ", "").split(":")[1] # voltage sent to valve (V)
	SETI = sentence[3].replace(" ", "").split(":")[1] # setpoint of the inner loop (ºC)
	SatFlag = sentence[4].replace(" ", "").split(":")[1] # pythonFlag

	sentence = TI + " , " + TO + " , " + CMD + " , " + SETI  + " , " + SatFlag

	return sentence


if __name__ == "__main__":
    main()
