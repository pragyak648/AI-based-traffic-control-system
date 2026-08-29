import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def setup_sumo():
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
    sumo_home = os.environ.get('SUMO_HOME')
    if sumo_home:
        tools = os.path.join(sumo_home, 'tools')
        if tools not in sys.path:
            sys.path.append(tools)

setup_sumo()
import sumolib

net_path = os.path.join(BASE_DIR, 'map.net.xml')
net = sumolib.net.readNet(net_path)
tls = net.getTrafficLights()

print(f'Traffic lights found: {len(tls)}')
for tl in list(tls)[:10]:
    print(f'  ID: {tl.getID()}')
