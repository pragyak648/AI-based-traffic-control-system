"""
add_traffic_lights.py
---------------------
Adds traffic lights to your SUMO network using netconvert.
Run this once to generate a new network file with traffic lights.
"""

import os
import sys
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_sumo_home():
    if "SUMO_HOME" in os.environ:
        return os.environ["SUMO_HOME"]
    candidates = [
        r"C:\Program Files (x86)\Eclipse\Sumo",
        r"C:\Program Files\Eclipse\Sumo",
        r"C:\Sumo",
        r"C:\sumo"
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None

SUMO_HOME = get_sumo_home()
PROJECT   = BASE_DIR

if not SUMO_HOME:
    print("[ERROR] SUMO installation not found.")
    sys.exit(1)

# ── Paths ──────────────────────────────────────────────
net_input  = os.path.join(PROJECT, 'MANITmap.net.xml')
net_output = os.path.join(PROJECT, 'MANITmap_with_tls.net.xml')
netconvert = os.path.join(SUMO_HOME, 'bin', 'netconvert.exe')

# ── Check netconvert exists ─────────────────────────────
if not os.path.exists(netconvert):
    print(f"[ERROR] netconvert not found at: {netconvert}")
    sys.exit(1)

print("[INFO] Adding traffic lights to network...")
print(f"  Input  : {net_input}")
print(f"  Output : {net_output}")

# ── Run netconvert ──────────────────────────────────────
cmd = [
    netconvert,
    '--sumo-net-file',     net_input,
    '--output-file',       net_output,
    '--tls.guess',         'true',      # auto-detect intersections needing TLS
    '--tls.guess.threshold', '3',       # min 3 roads meeting = traffic light
    '--tls.default-type',  'actuated',  # smart actuated signals (best for RL)
    '--tls.cycle.time',    '90',        # 90 second signal cycle
]

result = subprocess.run(cmd, capture_output=True, text=True)

if result.returncode == 0:
    print("[OK] Network with traffic lights saved!")

    # Verify
    sys.path.append(os.path.join(SUMO_HOME, 'tools'))
    import sumolib
    net = sumolib.net.readNet(net_output)
    tls = net.getTrafficLights()
    print(f"[OK] Traffic lights in new network: {len(tls)}")
    for tl in list(tls)[:10]:
        print(f"     ID: {tl.getID()}")

    print(f"\n[NEXT] Update simulation.sumocfg to use: map_with_tls.net.xml")

else:
    print("[ERROR] netconvert failed:")
    print(result.stderr)
