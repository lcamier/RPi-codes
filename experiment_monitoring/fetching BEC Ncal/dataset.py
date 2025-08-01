#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Aug 24 10:15:47 2021

@author: jp
Modified on 07/03/2025 by Léa CAMIER

Implements the base class Database for experiment monitoring.
It is currently set up to use InfluxDB.
"""


from datetime import datetime
from influxdb import InfluxDBClient

class Database():
    def __init__(self):
        self.port = 8086  # int
        self.name = "helium1"  # str
        self.client = InfluxDBClient(
                            host='10.117.55.221',  # Adresse IP de l'ordinateur A
                            port=self.port,
                            database=self.name
                            )

    def write(self, descr, unit, measurement, metadata, save_raw=False, raw=None):
        """Write measurement result to InfluxDB database."""
        json_dict = {}
        json_dict['measurement'] = descr
        
        # Les métadonnées restent dans les tags
        json_dict['tags'] = {'unit': unit}
        
        # Grafana assume UTC
        json_dict['time'] = datetime.utcnow().strftime("%m/%d/%Y %H:%M:%S")
        
        # Les champs contiennent cycle, sequence et value
        json_dict['fields'] = {
            'value': measurement,
            'cycle': metadata.get('cycle'),
            'sequence': metadata.get('sequence')
        }
        
        if save_raw:
            json_dict['fields']['raw'] = raw
        
        self.client.write_points([json_dict])
