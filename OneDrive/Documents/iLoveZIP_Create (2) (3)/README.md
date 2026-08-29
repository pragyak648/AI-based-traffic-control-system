# Autonomous Transportation Optimization (SUMO + PPO)

An intelligent traffic signal control system powered by Deep Reinforcement Learning (PPO) and SUMO simulation, featuring an interactive web dashboard.

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- **Python 3.8+** installed.
- **Eclipse SUMO** installed on Windows (default location: `C:\Program Files (x86)\Eclipse\Sumo`).

### 2. Install Required Python Packages
Open a terminal in this project directory and run:
```bash
pip install -r requirements.txt
```

---

## 🏃 Running the Application

### Option A: Run Web Dashboard
Start the Flask backend server which also serves the web frontend dashboard:
```bash
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```
Click **Run Simulation** on the dashboard to run an evaluation step and update real-time performance metrics!

---

### Option B: Train the PPO Model
To train a new PPO reinforcement learning model on the traffic network:
```bash
python train_ppo.py
```
Models will automatically save under the `./models/` directory.

---

### Option C: Evaluate & Plot Results
To run baseline vs PPO comparative evaluations and generate performance plots:
```bash
python evaluate_and_plot.py
```
Charts and summary statistics will be saved in the `./results/` folder.

---

## 🛠️ Project Structure
- `app.py` — Flask Web Server & API backend.
- `index.html` & `styles.css` — Interactive modern Web Dashboard.
- `sumo_gym_env.py` — Gymnasium-compatible SUMO Traffic Environment.
- `train_ppo.py` — Reinforcement Learning training script using Stable-Baselines3 PPO.
- `evaluate_and_plot.py` — Model evaluation and comparison chart generator.
- `traci_connection.py` — Low-level TraCI simulation interface.
- `add_traffic_lights.py` — Netconvert helper script.
- `simulation.sumocfg` — SUMO simulation configuration file.
