import time
import pandas as pd
from influxdb import InfluxDBClient
import paramiko


## This script is meant to be launched from the RPi computer and is a safety guard for the experiment. It allows to question the different temperatures 
## in the experiment and to send a stop file to qcontrol in case a temperature is too high 


# Thresholds  

df = pd.DataFrame({
 15     "name" : ['igbt_1_2','igbt_mot','q2','c2','q1','d1'],
 16     "threshold" : [40,40,40,40,40,40]
})

error_occurred = False   # allows to keep track of error occurence

def ssh_and_shutdown():
    """  Logs into the RPi via SSH """

    ip_address="10.117.54.106"    # ip_address of Linux
    username = "helium" 
    password = "He*lium"  # Password for SSH login (handled manually unless using key-based authentication

    command = "qcontrol-client stop"
    # command = 'date'  for testing purpose

    try: 
        ssh_client = paramiko.SSHClient()
        ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
       
        ssh_client.connect(hostname=ip_address, username=username, password=password)
        print('Successfully connected to the computer')
 
        # Execute the command
        stdin, stdout, stderr = ssh_client.exec_command(command)
        
        # Retrieve command output and errors
        output = stdout.read().decode()
        error = stderr.read().decode()
        
        # Print output and errors
        if output:
            print("Command Output:")
            print(output)
        if error:
            print("Command Error:")
            error_occurred = True
            print(error)
        return True

    except Exception as e:
        print(f"An error occurred: {e}")
        error_occurred = True
        return False
    
    finally:
        # Close the SSH connection
        ssh_client.close()
        print("Connection closed.")

 



def temperature_test():
    """
    Log into the helium1 database and compare the temperatures to the thresholds
    """
    bool_shutdown = False
    global error_occurred

    database = "helium1"
    # database = "restored_database"


    try:
        client = InfluxDBClient(host='localhost', port=8086)
        client.switch_database(database)
    except Exception as e:
        error_occurred = True
        print(f"Error connecting to database: {e}")
        return bool_shutdown

    for _, row in df.iterrows():
        measurement = row['name']
        threshold = row['threshold']
        # full_name = measurement + '_temp'
        full_name = measurement + '_temp_downsampled'


        if not bool_shutdown:
            query = f"SELECT last(value) FROM {full_name} LIMIT 1"
            try:
                result = client.query(query)
                points = list(result.get_points())
                if points:
                    current_temperature = points[0].get('last')

                    if current_temperature is not None:
                        print(f"The current temperature of {measurement} is: {current_temperature:.3g}°C, threshold: {threshold}°C")
                        if current_temperature > threshold:
                            print(f"WARNING: {measurement} temperature exceeds the threshold!")
                            bool_shutdown = True
                    else:
                        print(f"No valid data available for {measurement}.")
                        error_occurred = True
                else:
                    print(f"No data found for {measurement}.")
                    error_occurred = True
            except Exception as e:
                print(f"Error querying {measurement}: {e}")
                error_occurred = True

    return bool_shutdown



def main():
    global error_occurred  

    try:
        if temperature_test():
            print("#" * 25)
            print("!" * 25)
            print('SHUTDOWN')
            print("#" * 25)
            print("!" * 25)

            print('The experiment is about to shutdown because a temperature is too high.')
            if ssh_and_shutdown():
                print("Shutdown command executed successfully.")
            else:
                print("Failed to execute shutdown command.")
        else:
            if not error_occurred:  # check for errors along the way
                print('Everything is all right.')
    except Exception as e:
        error_occurred = True
        print(f"A critical error occurred: {e}")



if __name__ == "__main__":
    main()