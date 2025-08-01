import os
import subprocess
import time
import sys
from random import randint
from pathlib import Path
import numpy as np
import datetime, time, glob
import pandas as pd
from influxdb import InfluxDBClient
import paramiko

## This script is meant to be launch from the Linux experiment computer and is a safety guard for the experiment. It allows to question the different temperatures 
## in the experiment and to send a stop file to qcontrol in case a temperature is too high 


# Thresholds  

df = pd.DataFrame({
    "name" : ['source', 'igbt_1_2'],
    "threshold" : [-100,45]
})



def ssh(open_ssh):
"""  Logs into the RPi via SSH """

    ip_address="10.117.55.221"    # ip_address of RPi 
    username = "helium1" 
    password = "helium1"  # Password for SSH login (handled manually unless using key-based authentication)

    ssh_client = paramiko.SSHClient()
    ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    if open_ssh:
        ssh_client.connect(hostname=ip_address, username=username, password=password)
        print('Successfully connected to the RPi')
        remote_connection = ssh_client.invoke_shell()
    else :
        ssh_client.close



def temperature_test():
    """
    Log into the helium1 database and compare the temperatures to the thresholds
    """
    bool_shutdown = False
    database = "helium1"
    client = InfluxDBClient(host='localhost', port=8086)
    client.switch_database(database)

    for _, row in df.iterrows():
        measurement = row['name']
        threshold = row['threshold']
        full_name = measurement + '_temp'

        if not bool_shutdown:
            query = f"SELECT last(value) FROM {full_name} LIMIT 1"
            try:
                result = client.query(query)
                points = list(result.get_points())
                if points:
                    current_temperature = points[0]['last']
                    print(f"The current temperature of {measurement} is: {current_temperature:.3g}°C, threshold: {threshold}°C")
                    if current_temperature > threshold:
                        print(f"WARNING: {measurement} temperature exceeds the threshold!")
                        bool_shutdown = True
                else:
                    print(f"No data found for {measurement}.")
            except Exception as e:
                print(f"Error querying {measurement}: {e}")

    return bool_shutdown



def shutdown():
    ''' send a stop file of the experiment ''' 




def main():

    ssh(open_ssh=True)

    if temperature_test():
        print("#"*25)
        print("!"*25)
        print('SHUTDOWN')
        print("#"*25)
        print("!"*25)

        print('The experiment is about to  shutdown because a temperature is too high')
        ssh(open_ssh=False)                                              # close the ssh connection and shutdown the experiment locally 
        shutdown() 

    else : 
        print('Everything is all right...')
        

    ssh(open_ssh=False)

if __name__ == "__main__":
    main()