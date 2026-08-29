import subprocess
import os

def generate_assets():
    print("Generating network file (mini_map.net.xml)...")
    # Command to generate 1x1 grid with attachments and 2 lanes per road, with A0 set as TLS.
    cmd = [
        "netgenerate",
        "--grid",
        "--grid.number=1",
        "--grid.length=150",
        "--grid.attach-length=150",
        "--default.lanenumber=2",
        "--tls.set", "A0",
        "--output-file", "mini_map.net.xml"
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("Error generating network:")
        print(result.stderr)
        raise RuntimeError("netgenerate failed")
    print("Network generated successfully.")

    print("Generating routes file (mini_routes.rou.xml)...")
    routes_xml = """<routes>
    <vType id="car" accel="2.6" decel="4.5" sigma="0.5" length="5.0" minGap="2.5" maxSpeed="13.89" />
    
    <route id="r_ns" edges="top0A0 A0bottom0" />
    <route id="r_sn" edges="bottom0A0 A0top0" />
    <route id="r_ew" edges="right0A0 A0left0" />
    <route id="r_we" edges="left0A0 A0right0" />

    <flow id="f_ns" type="car" route="r_ns" begin="0" end="3600" period="4" departLane="best" />
    <flow id="f_sn" type="car" route="r_sn" begin="0" end="3600" period="4" departLane="best" />
    <flow id="f_ew" type="car" route="r_ew" begin="0" end="3600" period="4" departLane="best" />
    <flow id="f_we" type="car" route="r_we" begin="0" end="3600" period="4" departLane="best" />
</routes>
"""
    with open("mini_routes.rou.xml", "w") as f:
        f.write(routes_xml)
    print("Routes file generated successfully.")

    print("Generating configuration file (mini_traffic.sumocfg)...")
    cfg_xml = """<configuration>
    <input>
        <net-file value="mini_map.net.xml"/>
        <route-files value="mini_routes.rou.xml"/>
    </input>
    <time>
        <begin value="0"/>
        <end value="3600"/>
    </time>
    <report>
        <no-step-log value="true"/>
        <no-warnings value="true"/>
    </report>
</configuration>
"""
    with open("mini_traffic.sumocfg", "w") as f:
        f.write(cfg_xml)
    print("Configuration file generated successfully.")

if __name__ == "__main__":
    generate_assets()
