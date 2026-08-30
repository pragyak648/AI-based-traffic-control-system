import traci
import sumolib
import sys
import os

# =============== CONFIGURATION ===============
SUMO_CONFIG = "simulation.sumocfg"   # change this
MAX_GREEN = 60      # maximum green time
MIN_GREEN = 10      # minimum green time
STEP_LENGTH = 1     # simulation step
# ============================================


def get_lane_vehicle_count(lane_id):
    """Return number of vehicles on a lane"""
    return traci.lane.getLastStepVehicleNumber(lane_id)


def set_green_phase(tls_id, phase_index, duration):
    """Set traffic light phase and duration"""
    traci.trafficlight.setPhase(tls_id, phase_index)
    traci.trafficlight.setPhaseDuration(tls_id, duration)


def adaptive_control(tls_id):
    lanes = traci.trafficlight.getControlledLanes(tls_id)

    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()

        lane_counts = {}
        for lane in lanes:
            lane_counts[lane] = get_lane_vehicle_count(lane)

        # Select lane with highest vehicles
        busiest_lane = max(lane_counts, key=lane_counts.get)
        max_vehicles = lane_counts[busiest_lane]

        # Calculate green time dynamically
        green_time = MIN_GREEN + (max_vehicles * 2)
        green_time = min(green_time, MAX_GREEN)

        # Get current phase
        current_phase = traci.trafficlight.getPhase(tls_id)

        print("Lane counts:", lane_counts)
        print("Busiest lane:", busiest_lane)
        print("Green Time:", green_time)

        set_green_phase(tls_id, current_phase, green_time)

        for _ in range(int(green_time)):
            traci.simulationStep()


def main():
    if 'SUMO_HOME' not in os.environ:
        candidates = [
            r"C:\Program Files (x86)\Eclipse\Sumo",
            r"C:\Program Files\Eclipse\Sumo",
            r"C:\Sumo",
            r"C:\sumo"
        ]
        for c in candidates:
            if os.path.exists(c):
                os.environ['SUMO_HOME'] = c
                break

    if 'SUMO_HOME' in os.environ:
        tools = os.path.join(os.environ['SUMO_HOME'], 'tools')
        if tools not in sys.path:
            sys.path.append(tools)
    else:
        sys.exit("Please declare SUMO_HOME or install SUMO.")

    sumoBinary = "sumo-gui"   # use "sumo" for faster runs
    traci.start([sumoBinary, "-c", SUMO_CONFIG])

    tls_ids = traci.trafficlight.getIDList()
    if not tls_ids:
        print("No traffic lights found!")
        return

    tls_id = tls_ids[0]  # taking first traffic light
    print("Controlling Traffic Light:", tls_id)

    adaptive_control(tls_id)

    traci.close()


if __name__ == "__main__":
    main()