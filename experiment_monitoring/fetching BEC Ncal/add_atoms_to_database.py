#!/usr/bin/env python
# -*- mode:Python; coding: utf-8 -*-

# ----------------------------------
# Created on the Thu Mar 06 2025 by Victor
#
# Developped by Lea & Victor
#
# Last (big) change on the 07/03/2025 by Léa 
#
# Copyright (c) 2025 - Helium1@LCF
# ----------------------------------
#
"""
Content of add_atoms_to_database.py

This programm adds metadata of the current experiment on the Graphana database
"""


import os
from random import randint
from pathlib import Path
import numpy as np
import datetime, time, glob
from heliumtools.misc.gather_data import (
    obtain_arrival_times,
    fit_BEC_arrival_time,
    apply_ROI,
    apply_ROD,
    load_metadata,
)
from dataset import Database

now = datetime.datetime.now()
import seaborn as sns
import pandas as pd
import matplotlib.pyplot as plt
from math import ceil
from matplotlib.animation import FuncAnimation


# Obtenez le nom du système d'exploitation
if os.path.sep == "/":
    root = "/mnt/manip_E"
else:
    root = "E:\\"

ROI = {"T": [310, 315], "X": [-40, 40], "Y": [-40, 40]}
ROI_for_fit = {"T": [310, 315], "X": [-40, 40], "Y": [-40, 40]}
ROD = {}


metadata_to_add = [
    "Number of Atoms in ROI",
    "signal BEC Arrival Time (ms)",
    "signal BEC Nint (dimensionless)",
    "signal BEC max flux (dimensionless)",
]


def get_last_atoms_file(root):
    """Returns the last atom file of today's dictionary

    Parameters
    ----------
    root : _type_
        _description_

    Returns
    -------
    _type_
        _description_
    """
    now = datetime.datetime.now()
    path = os.path.join(
        root,
        "{}".format(now.year),
        "{:0>2d}".format(now.month),
        "{:0>2d}".format(now.day),
        "**",
        "*.atoms",
    )
    files = glob.glob(path)  # liste de fichiers .atoms.
    files.sort(key=os.path.getmtime)
    if not files:
        print("No file found in ", path)
        return None

    # if you take the last one, it might break the reconstruction programm (not sure about that)
    return files[-2]


def get_data(path):
    v_perp_x = 1.02  # mm/ns
    v_perp_y = 1.13  # mm/ns
    time_resolution = 1.2e-10

    atoms_file = np.fromfile(f"{path}", dtype="uint64")
    atoms = atoms_file * time_resolution

    events_list = atoms.reshape(int(len(atoms) / 4), 4).T

    Xmcp = 0.5 * v_perp_x * 1e9 * (events_list[1] - events_list[0])
    Ymcp = 0.5 * v_perp_y * 1e9 * (events_list[3] - events_list[2])

    X = (Xmcp + Ymcp) / np.sqrt(2)
    Y = (Ymcp - Xmcp) / np.sqrt(2)
    T = (events_list[0] + events_list[1] + events_list[2] + events_list[3]) / 4

    T = T * 1e3

    return (X, Y, T)


import random

metadata = ["json", "2000"]  # this is the medatada  type we want to gather
last_cycle = ""
minuteur = datetime.datetime.now()
while True:

    new_cycle = get_last_atoms_file(root)

    time.sleep(5)

    if not new_cycle:
        print(new_cycle)
        continue
    if new_cycle != last_cycle:
        minuteur = datetime.datetime.now()
        last_cycle = new_cycle

        # load data of the current cycle
        (X, Y, T) = get_data(new_cycle)
        atoms = pd.DataFrame({"T": T, "X": X, "Y": Y})

        ans, failed_status = fit_BEC_arrival_time(
            atoms,
            new_cycle,
            show_fit=False,
            ROI_for_fit=ROI_for_fit,
            histogramm_width=0.01,
            width_saturation=0,
        )  # ans is a dictionary with the fit result
        atoms = apply_ROI(atoms, ROI)
        atoms = apply_ROD(atoms, ROD)

        if failed_status:
            print(f"[WARN] : BEC not fitted (file : {new_cycle}).")
        ans["Number of Atoms in ROI"] = len(atoms)
        cycle_prefix = new_cycle.replace(".atoms", "")
        ## we load metadata
        for meta in metadata:
            ans.update(load_metadata(cycle_prefix, meta, show_error=True))
        #### ans is the dictionary with all possible metadata
        ## we choose to print only the key in the metadata_to_add list
        for col in metadata_to_add:
            try:
                print(f"{col} : {ans[col]}")
            except Exception as e:
                pass


    # Initialize the database
    db = Database()
    
    # Extract metadata from the file name
    sequence = cycle_prefix.split("/")[-1].split("_")[0]  # Extract the sequence from the file name
    
    cycle = cycle_prefix.split("_")[-1]  # Extract the cycle from the file name

    # print(sequence)
    # print(cycle)
    
    # Create the metadata dictionary
    metadata_dict = {
        "sequence": sequence,
        "cycle": cycle
    }
    
    # Check if "Number of Atoms in ROI" is available before writing
    if "Number of Atoms in ROI" in ans:
        db.write(
            descr="atoms_ROI",
            unit="count",
            measurement=ans["Number of Atoms in ROI"],
            metadata=metadata_dict
        )
        print(f"[INFO] Data sent: {ans['Number of Atoms in ROI']} atoms, Sequence {sequence}, Cycle {cycle}")
    else:
        print("[WARN] Unable to send data: value not available.")
