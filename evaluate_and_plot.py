import os
import numpy as np
import matplotlib.pyplot as plt
from stable_baselines3 import PPO
from sumo_gym_env import SumoGymEnv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "models", "ppo_sumo_v5_final.zip")
RESULTS_DIR = os.path.join(BASE_DIR, "results")
os.makedirs(RESULTS_DIR, exist_ok=True)

N_EVAL_EPS = 20


# =========================================================
# 🔹 COMMON WAITING TIME FUNCTION
# =========================================================
def get_avg_wait(conn):
    """Get average waiting time using a specific TraCI connection."""
    vehicles = conn.vehicle.getIDList()
    if not vehicles:
        return None
    return np.mean([conn.vehicle.getWaitingTime(v) for v in vehicles])


# =========================================================
# 🔹 BASELINE (FIXED-TIME)
# =========================================================
def run_baseline(n_episodes=N_EVAL_EPS):
    print(f"\n[INFO] Running baseline ({n_episodes} episodes)...")

    results = []
    env = SumoGymEnv(label="eval_baseline")

    for ep in range(n_episodes):
        obs, _ = env.reset()

        done = False
        waits = []
        throughput = 0

        while not done:
            action = env.action_space.sample()  # fixed/random baseline
            obs, reward, term, trunc, info = env.step(action)
            done = term or trunc

            w = get_avg_wait(env.conn)
            if w is not None:
                waits.append(w)

            try:
                throughput += env.conn.simulation.getArrivedNumber()
            except Exception:
                pass

        results.append({
            "wait_series": waits,
            "avg_wait": np.mean(waits) if waits else 0,
            "throughput": throughput
        })

        print(f"  Baseline ep {ep+1}: wait={results[-1]['avg_wait']:.2f}s | throughput={throughput}")

    env.close()

    avg = {
        "avg_wait": np.mean([r["avg_wait"] for r in results]),
        "throughput": np.mean([r["throughput"] for r in results])
    }

    return avg, results


# =========================================================
# 🔹 PPO AGENT
# =========================================================
def run_agent(n_episodes=N_EVAL_EPS):
    print(f"\n[INFO] Running PPO agent ({n_episodes} episodes)...")

    model = PPO.load(MODEL_PATH)
    env = SumoGymEnv(label="eval_ppo")

    results = []

    for ep in range(n_episodes):
        try:
            obs, _ = env.reset()
            done = False

            waits = []
            throughput = 0

            while not done:
                action, _ = model.predict(obs, deterministic=True)
                obs, reward, term, trunc, info = env.step(action)
                done = term or trunc

                w = get_avg_wait(env.conn)
                if w is not None:
                    waits.append(w)

                try:
                    throughput += env.conn.simulation.getArrivedNumber()
                except Exception:
                    pass

            results.append({
                "wait_series": waits,
                "avg_wait": np.mean(waits) if waits else 0,
                "throughput": throughput
            })

            print(f"  PPO ep {ep+1}: wait={results[-1]['avg_wait']:.2f}s | throughput={throughput}")

        except Exception as e:
            print(f"[ERROR] Episode {ep+1} failed:", e)

    env.close()

    avg = {
        "avg_wait": np.mean([r["avg_wait"] for r in results]) if results else 0,
        "throughput": np.mean([r["throughput"] for r in results]) if results else 0,
    }

    return avg, results


# =========================================================
# 🔹 BAR CHART
# =========================================================
def plot_comparison(baseline_avg, agent_avg):
    labels = ["Fixed-Time", "PPO"]

    fig, axs = plt.subplots(1, 2, figsize=(10, 4))

    # Waiting Time
    axs[0].bar(labels, [baseline_avg["avg_wait"], agent_avg["avg_wait"]])
    axs[0].set_title("Average Waiting Time")
    axs[0].set_ylabel("Seconds")

    # Throughput
    axs[1].bar(labels, [baseline_avg["throughput"], agent_avg["throughput"]])
    axs[1].set_title("Throughput")
    axs[1].set_ylabel("Vehicles")

    plt.tight_layout()
    path = os.path.join(RESULTS_DIR, "comparison_chart.png")
    plt.savefig(path)
    print(f"[✓] Chart saved: {path}")
    plt.close()


# =========================================================
# 🔹 BOXPLOTS (FIXED PROPERLY)
# =========================================================
def plot_boxplots(baseline_results, agent_results):

    baseline_waits = [w for r in baseline_results for w in r["wait_series"]]
    agent_waits = [w for r in agent_results for w in r["wait_series"]]

    baseline_thr = [r["throughput"] for r in baseline_results]
    agent_thr = [r["throughput"] for r in agent_results]

    # Waiting
    plt.figure()
    plt.boxplot([baseline_waits, agent_waits], labels=["Fixed-Time", "PPO"])
    plt.title("Waiting Time Distribution")
    plt.ylabel("Seconds")
    path1 = os.path.join(RESULTS_DIR, "boxplot_wait.png")
    plt.savefig(path1)
    print("[✓] Waiting boxplot saved")
    plt.close()

    # Throughput
    plt.figure()
    plt.boxplot([baseline_thr, agent_thr], labels=["Fixed-Time", "PPO"])
    plt.title("Throughput Distribution")
    plt.ylabel("Vehicles")
    path2 = os.path.join(RESULTS_DIR, "boxplot_throughput.png")
    plt.savefig(path2)
    print("[✓] Throughput boxplot saved")
    plt.close()


# =========================================================
# 🔹 REPORT
# =========================================================
def save_report(baseline_avg, agent_avg):
    wait_imp = 0
    thr_imp = 0

    if baseline_avg["avg_wait"] > 0:
        wait_imp = (baseline_avg["avg_wait"] - agent_avg["avg_wait"]) / baseline_avg["avg_wait"] * 100

    if baseline_avg["throughput"] > 0:
        thr_imp = (agent_avg["throughput"] - baseline_avg["throughput"]) / baseline_avg["throughput"] * 100

    report = f"""
RESULTS SUMMARY

Waiting Time:
Baseline : {baseline_avg['avg_wait']:.2f}s
PPO      : {agent_avg['avg_wait']:.2f}s
Improvement : {wait_imp:.1f}%

Throughput:
Baseline : {baseline_avg['throughput']:.0f}
PPO      : {agent_avg['throughput']:.0f}
Improvement : {thr_imp:.1f}%
"""

    path = os.path.join(RESULTS_DIR, "evaluation_report.txt")
    with open(path, "w") as f:
        f.write(report)

    print("[✓] Report saved")


# =========================================================
# 🔹 MAIN
# =========================================================
def main():
    print("\n🚀 STARTING EVALUATION...\n")

    baseline_avg, baseline_results = run_baseline()
    print("\nBaseline Avg:", baseline_avg)

    agent_avg, agent_results = run_agent()
    print("\nAgent Avg:", agent_avg)

    if not baseline_results or not agent_results:
        print("❌ No data collected!")
        return

    plot_comparison(baseline_avg, agent_avg)
    plot_boxplots(baseline_results, agent_results)
    save_report(baseline_avg, agent_avg)

    print("\n📁 Results saved in:", RESULTS_DIR)
    print("✅ DONE")


# =========================================================
if __name__ == "__main__":
    main()