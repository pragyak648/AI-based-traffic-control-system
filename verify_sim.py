import os
import sys

# Ensure SUMO_HOME is set and tools are imported
if 'SUMO_HOME' in os.environ:
    tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
    sys.path.append(tools)
else:
    sys.exit("Please declare environment variable 'SUMO_HOME'")

import traci

def run_verification():
    # Use sumo.exe command-line binary
    sumo_binary = os.path.join(os.environ['SUMO_HOME'], 'bin', 'sumo.exe')
    sumo_cmd = [sumo_binary, "-c", "mini_traffic.sumocfg"]

    print("Starting TraCI with command:", " ".join(sumo_cmd))
    traci.start(sumo_cmd)
    print("SUMO simulation started successfully via TraCI.")

    for step in range(1, 101):
        traci.simulationStep()
        vehicles = traci.vehicle.getIDList()
        if step % 10 == 0:
            print(f"Step {step}: {len(vehicles)} vehicles in network.")
            
    traci.close()
    print("SUMO simulation completed and closed successfully.")

if __name__ == "__main__":
    run_verification()
