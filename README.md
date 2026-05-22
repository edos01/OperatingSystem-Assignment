# EduOS-dekhani 🚀
> **An Interactive Educational Operating System Simulator & Visualization Console**

EduOS-dekhani is a premium, cross-platform educational sandbox that simulates core operating system subsystems. By combining a low-level **C Core** with a **Python Orchestrator & Scheduling Engine** and a **Sleek Web-based Dashboard**, it bridges the gap between theoretical OS concepts and visual execution.

---

## 🎨 Features & Capabilities

### 1. C Core Subsystem Simulation
- **Process Manager**: Real Process Control Blocks (PCBs) tracking PID, Parent PID, state transitions, registers, program counter, and simulated memory bounds.
- **Thread Manager**: Thread Control Blocks (TCBs) mapping threads to processes with support for yield, context switching, and multi-threaded simulation (1:1, Many:1, and M:N mapping).
- **IPC Module**:
  - **Shared Memory**: Simulated physical RAM segments protected by mutexes, demonstrating race conditions and lock syncs.
  - **Message Queues**: Circulating messaging buffers allowing non-blocking or blocking reads and writes.
  - **Pipes**: Direct data streaming between processes.

### 2. Python Scheduling Suite
- **5 High-Fidelity Algorithms**:
  - **FCFS** (First-Come, First-Served)
  - **SJF** (Shortest Job First) — Preemptive & Non-Preemptive
  - **Round Robin** with interactive time-quantum settings
  - **Priority Scheduling** — Preemptive & Non-Preemptive, equipped with **aging mechanics** to show starvation mitigation.
  - **MLFQ** (Multilevel Feedback Queue) — 3 priority tiers with demotion/promotion metrics.

### 3. Glassmorphism Visual Dashboard
- **Live Gantt Charts**: Dynamic, real-time coloring showing which process occupies the CPU at any millisecond.
- **Node State Diagrams**: Visualized PCB nodes moving in real-time between `READY`, `RUNNING`, `BLOCKED`, and `TERMINATED` states.
- **IPC Monitor**: Watch packets travel through queues and values mutate inside shared memory blocks in real time.
- **Live Performance Dashboard**: Bar charts comparing Average Waiting Time, Response Time, and Turnaround Time side-by-side.
- **C Core Shell**: An active log window parsing JSON stream outputs directly from the C subprocess.

---

## 📁 Directory Structure

```
EduOS-dekhani/
│
├── .gitignore
├── README.md
│
├── c_core/
│   ├── Makefile
│   ├── process_manager.h
│   ├── process_manager.c
│   ├── thread_manager.h
│   ├── thread_manager.c
│   ├── ipc_module.h
│   ├── ipc_module.c
│   └── main_sim.c
│
├── python_scheduler/
│   ├── requirements.txt
│   ├── scheduler_sim.py
│   ├── sample_processes.csv
│   ├── verify_sim.py
│   └── controller/
│       ├── main_controller.py
│       ├── templates/
│       │   └── index.html
│       └── static/
│           ├── style.css
│           └── app.js
│
└── docs/
    ├── report.md
    └── screenshots/
```

---

## 🛠️ Getting Started & Prerequisites

### Prerequisites
- **Python 3.8+** (with `pip`)
- **C Compiler**: `gcc` / MinGW (Windows) or Clang/GCC (Mac/Linux).

### Quick Start in 3 Steps

#### 1. Install Python Dependencies
```bash
cd python_scheduler
pip install -r requirements.txt
```

#### 2. Build the C Core Simulation
You can compile using `make` inside the `c_core` folder:
```bash
cd c_core
make
```
*(Alternatively, the Python controller will automatically attempt to compile the C core upon launch if a compiler is found in your system's PATH).*

#### 3. Run the Simulation Dashboard
```bash
python controller/main_controller.py
```
Open your favorite web browser and navigate to: **`http://localhost:8000`**

---

## 🧪 Running Automated Verification Tests
We have built a comprehensive unit testing script that tests both the C binary operations and the Python scheduler's calculation accuracy.

To run tests:
```bash
python python_scheduler/verify_sim.py
```

---

## 📚 Educational Core Concepts Taught
- **Starvation & Aging**: Watch how low-priority threads are starved of CPU time and how setting the "aging" rate gradually raises their priority.
- **Race Conditions**: Spawn threads without locks writing to the same shared memory address to observe visual corruption, then toggle the "Mutex Lock" to watch them cooperate seamlessly.
- **Context Switches**: Measure the cycle overhead required to swap out registers and registers stack pointers during a context switch.
