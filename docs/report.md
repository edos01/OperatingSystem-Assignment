# Educational OS Report: EduOS-dekhani Subsystems
> **Author:** Antigravity AI & dekhani  
> **Topic:** Educational Operating System Simulation Study  
> **Version:** 1.0.0

---

## 1. Process Management & The PCB

An Operating System manages active programs by wrapping them in an abstraction called a **Process**. To track the state, memory, execution progress, and execution context of a process, the OS maintains a dedicated data structure inside kernel space called the **Process Control Block (PCB)**.

### Implementation in EduOS-dekhani
In our C Core implementation (`c_core/process_manager.h`), a PCB is represented by a robust struct containing:
- **Identifier (`pid`)**: Unique integer mapping.
- **Process State (`state`)**: Transitions between four states:
  - `READY`: Process is loaded in memory and waiting for allocation by the CPU scheduler.
  - `RUNNING`: Process occupies the simulated CPU and is actively executing instructions.
  - `BLOCKED`: Process is suspended due to an unresolved block (e.g. waiting for a Mutex lock or empty message queue).
  - `TERMINATED`: Process completed its burst requirements and is awaiting reclamation.
- **Simulated Register Context (`registers`)**: Array representing general-purpose CPU registers saved during a context switch.
- **Simulated Memory Allocation (`memory_base` & `memory_limit`)**: Simulated base/limit page allocation boundaries demonstrating virtual memory bounds.

---

## 2. Thread Management & The TCB

A **Thread** is the smallest unit of execution that an operating system can schedule. Unlike a process, threads sharing a parent process also share their virtual address space, files, and IPC descriptors, while maintaining their own unique:
- **Thread Control Block (TCB)**.
- **Program Counter (PC)**.
- **Registers state**.
- **Execution Stack**.

### Concurrency in EduOS-dekhani
Our simulation maps threads directly within processes. The C core (`c_core/thread_manager.c`) models:
- **Context Switches**: Saving register state of thread `T_A` to its TCB, transitioning its state to `READY`, loading the register state of thread `T_B` from its TCB, transitioning it to `RUNNING`.
- **Educational Cost Metric**: Every thread context switch triggers a simulated **10 CPU cycles cost overhead**, teaching students that high concurrency and thread context switching introduces overhead and resource consumption.

---

## 3. CPU Scheduling Algorithms

The CPU scheduler determines which ready process is scheduled next. EduOS-dekhani implements five primary CPU scheduling algorithms inside `python_scheduler/scheduler_sim.py`:

### 1. First-Come, First-Served (FCFS)
- **Type**: Non-preemptive.
- **Concept**: Simplest queue algorithm. Runs processes in order of arrival.
- **Disadvantage**: Susceptible to the **Convoy Effect**, where long processes arriving first block shorter processes behind them, raising average waiting times.

### 2. Shortest Job First (SJF - Preemptive & Non-Preemptive)
- **Type**: Preemptive (Shortest Remaining Time First) or Non-preemptive.
- **Concept**: Chooses the process with the shortest CPU burst time next.
- **Fact**: Proven mathematically optimal for minimizing average waiting times. Preemptive version swaps running processes immediately if a newly arrived process has a shorter remaining burst.

### 3. Round Robin (RR)
- **Type**: Preemptive.
- **Concept**: Each process gets a uniform time slice (**Time Quantum**). If it doesn't complete, it is rotated to the end of the ready queue.
- **Trade-off**: Quantum size is critical. Too small causes excessive context-switch overhead; too large degenerates into FCFS.

### 4. Priority Scheduling (with Aging)
- **Type**: Preemptive & Non-preemptive.
- **Concept**: CPU is allocated to the highest-priority process.
- **Starvation & Aging**: Low-priority processes may wait indefinitely ("starve"). We implement **Aging**—gradually increasing the priority of processes as they wait in the ready queue—guaranteeing eventual execution.

### 5. Multilevel Feedback Queue (MLFQ)
- **Type**: Highly Adaptive Preemptive.
- **Concept**: Maintains 3 separate queues with varying priorities and quantums:
  - **Queue 0 (Q0)**: Priority 1 (highest), Round Robin with Time Quantum = 2.
  - **Queue 1 (Q1)**: Priority 2, Round Robin with Time Quantum = 4.
  - **Queue 2 (Q2)**: Priority 3, First-Come, First-Served.
- **Dynamics**: Processes enter Q0. If they consume their full quantum without yielding, they are demoted to Q1, and eventually Q2. Interactive jobs completing quickly stay in Q0. Starving processes in Q2 are promoted back up (promotions) after sitting in ready state for too long.

---

## 4. Inter-Process Communication (IPC) & Mutexes

IPC allows separate processes to transfer data and synchronize execution. EduOS-dekhani implements three core models in C:

### 1. Shared Memory & Mutex Protection
Shared memory provides the fastest way to communicate since multiple processes map a block of physical RAM into their address space directly.
- **Race Condition Vulnerability**: Without synchronization, concurrent writes corrupt data.
- **Mutex Lock / Semaphores**: Protects the segment. A process must run `SHM_LOCK` to acquire ownership. Others running `SHM_LOCK` fail and are simulated as blocked.
- **Educational Simulation**: If a process writes to memory in our simulator without holding the lock, a **Race Condition Warning** is logged, demonstrating data corruption risks visually!

### 2. Circular Message Queues
Message queues provide structured, operating system-managed FIFO packet buffers.
- **Blocking / Non-Blocking**: Sending into a full queue returns buffer-full alerts (blocking simulation). Reading from an empty queue returns empty alerts.

### 3. Pipes
Unidirectional byte streams that connect the output of one process to the input of another. In our core, it's simulated as a ring buffer with read/write offsets, illustrating producer-consumer mechanics.
