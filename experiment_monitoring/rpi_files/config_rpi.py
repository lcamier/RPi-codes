#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Jun 18 16:35:44 2021

@author: jp

Configuration file for experiment monitoring.

This file regroups all user input for individual setups. Enter all required
information in all sections for the proposed sensors and lab equipment below,
or feel free to add any new hardware interface you want to connect.
"""


""" ---------- GENERAL SETUP ---------- """


# Define interval [s] for data acquisition (+ execution time):
acq_interv = 3


""" ---------- SENSOR SETUP ---------- """


# Import all specific sensor classes:
from expmonitor.classes.phidget_tc import PhidgetTC
from expmonitor.classes.tpg261 import TPG261
from expmonitor.classes.tpg300 import TPG300
from expmonitor.classes.ups.eaton_ups import EatonUPS
from expmonitor.classes.adc.arduino_adc_he1 import ArduinoADC_he1

# Setup Phidgets:
tc1 = PhidgetTC('mot_cluster', 2, 3)
tc2 = PhidgetTC('source',2,2)
tc3 = PhidgetTC('igbt_1_2',2,1)
tc4 = PhidgetTC('igbt_mot',2,0)
tc5 = PhidgetTC('water_cooling_input',1,3)
tc6 = PhidgetTC('zs_input',1,2)
tc7 = PhidgetTC('climatisation',1,1)
tc8 = PhidgetTC('zs_output',1,0)
tc9 = PhidgetTC('q2',3,3)
tc10 = PhidgetTC('c2',3,2)
tc11 = PhidgetTC('q1',3,1)
tc12 = PhidgetTC('d1',3,0)



# Setup data from climatisation feedback loop 

tc13 = ArduinoADC_he1('AC',selected_variable='TI')
tc14 = ArduinoADC_he1('Science Table',selected_variable='TO')
seti = ArduinoADC_he1('Set Point', selected_variable='SETI')
#cmd= ArduinoADC_he1('voltage',selected_variable='CMD')

# Setup serial devices:

# Setup analog devices via Arduino:

# Setup batteries:



""" ---------- DETAILS ---------- """


# Exception logging:
overwrite_log_file = True  # Replace old log file each time exec is run
log_full_tb = False  # Log entire traceback for exceptions, not just one line

# Debugging:
verbose = False  # Prints exception traceback to stdout
