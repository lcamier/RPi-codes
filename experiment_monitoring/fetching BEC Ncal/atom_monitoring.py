#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import time
import datetime
import numpy as np
import pandas as pd
import glob
import sys
from heliumtools.misc.gather_data import (
    fit_BEC_arrival_time,
    apply_ROI,
    apply_ROD,
    load_metadata,
)
from dataset import Database
from influxdb.exceptions import InfluxDBServerError

# Define the root directory based on the operating system
ROOT = "/mnt/manip_E" if os.path.sep == "/" else "E:\\"

# Define Regions of Interest (ROI) and metadata to extract
ROI = {"T": [310, 315], "X": [-40, 40], "Y": [-40, 40]}
ROI_for_fit = {"T": [310, 315], "X": [-40, 40], "Y": [-40, 40]}
ROD = {}

# List of metadata fields to extract
METADATA_TO_ADD = [
    "Number of Atoms in ROI",
    "signal BEC Arrival Time (ms)",
    "signal BEC Nint (dimensionless)",
    "signal BEC max flux (dimensionless)",
]

def get_last_atoms_file(root):
    """Returns the latest .atoms file from today's directory"""
    now = datetime.datetime.now()
    path = os.path.join(root, f"{now.year}", f"{now.month:02d}", f"{now.day:02d}", "**", "*.atoms")
    files = glob.glob(path)
    files.sort(key=os.path.getmtime)

    return files[-2] if files else None  # Return the second-to-last file (avoiding incomplete ones)

def get_data(path):
    """Loads and processes data from a .atoms file"""
    v_perp_x, v_perp_y, time_resolution = 1.02, 1.13, 1.2e-10  # mm/ns and resolution
    atoms_file = np.fromfile(path, dtype="uint64") * time_resolution
    events_list = atoms_file.reshape(-1, 4).T  # Reshape into 4 columns

    # Compute MCP coordinates
    Xmcp = 0.5 * v_perp_x * 1e9 * (events_list[1] - events_list[0])
    Ymcp = 0.5 * v_perp_y * 1e9 * (events_list[3] - events_list[2])

    # Convert to X, Y coordinates in a rotated basis
    X = (Xmcp + Ymcp) / np.sqrt(2)
    Y = (Ymcp - Xmcp) / np.sqrt(2)
    
    # Compute time in milliseconds
    T = (events_list[0] + events_list[1] + events_list[2] + events_list[3]) / 4 * 1e3  

    return pd.DataFrame({"T": T, "X": X, "Y": Y})

def write_to_database(db, descr, unit, measurement, metadata, retries=3):
    """Writes data to the database with error handling and retries"""
    for attempt in range(retries):
        try:
            db.write(descr=descr, unit=unit, measurement=measurement, metadata=metadata)
            return True
        except InfluxDBServerError as e:
            print(f"[ERROR] InfluxDB: {e} (Attempt {attempt + 1}/{retries})")
            time.sleep(5)
    print("[ERROR] Failed to write after multiple attempts.")
    return False

def main():
    """Main script execution"""
    db = Database()
    new_cycle = get_last_atoms_file(ROOT)

    if not new_cycle:
        print("[INFO] No .atoms file found.")
        return

    print(f"[INFO] Processing file: {new_cycle}")
    
    try:
        # Load and preprocess atom data
        atoms = get_data(new_cycle)
        
        # Fit BEC arrival time
        ans, failed_status = fit_BEC_arrival_time(
            atoms, new_cycle, show_fit=False, ROI_for_fit=ROI_for_fit, histogramm_width=0.01, width_saturation=0
        )

        # Apply ROI and ROD filters
        atoms = apply_ROI(atoms, ROI)
        atoms = apply_ROD(atoms, ROD)

        if failed_status:
            print(f"[WARN] BEC fitting failed ({new_cycle}).")
        
        ans["Number of Atoms in ROI"] = len(atoms)  # Store atom count

        # Extract metadata from filename
        cycle_prefix = new_cycle.replace(".atoms", "")
        for meta in ["json", "2000"]:
            ans.update(load_metadata(cycle_prefix, meta, show_error=True))

        # Print selected metadata
        for col in METADATA_TO_ADD:
            try:
                print(f"{col} : {ans[col]}")
            except Exception as e:
                pass

        # Extract sequence and cycle numbers
        sequence, cycle = cycle_prefix.split("/")[-1].split("_")[0], cycle_prefix.split("_")[-1]
        metadata_dict = {"sequence": sequence, "cycle": cycle}

        # Write data to the database
        if "Number of Atoms in ROI" in ans:
            success = write_to_database(db, "atoms_ROI", "count", ans["Number of Atoms in ROI"], metadata_dict)
            if success:
                print(f"[INFO] {ans['Number of Atoms in ROI']} atoms recorded (Sequence: {sequence}, Cycle: {cycle})")
        else:
            print("[WARN] No valid data to send.")

    except Exception as e:
        print(f"[ERROR] {e}")
        time.sleep(2)

if __name__ == "__main__":
    main()
