import copy

class ProcessSim:
    def __init__(self, pid, name, arrival_time, burst_time, priority, thread_count=1):
        self.pid = pid
        self.name = name
        self.arrival_time = arrival_time
        self.burst_time = burst_time
        self.remaining_time = burst_time
        self.priority = priority
        self.thread_count = thread_count
        self.threads = [f"T{pid}_{i+1}" for i in range(thread_count)]
        self.active_thread_idx = 0

        # Metrics tracking
        self.start_time = -1
        self.end_time = -1
        self.waiting_time = 0
        self.turnaround_time = 0
        self.response_time = -1

        # MLFQ tracking
        self.mlfq_queue_idx = 0
        self.time_spent_in_current_queue = 0
        self.wait_time_in_ready_queue = 0

    def reset(self):
        self.remaining_time = self.burst_time
        self.start_time = -1
        self.end_time = -1
        self.waiting_time = 0
        self.turnaround_time = 0
        self.response_time = -1
        self.mlfq_queue_idx = 0
        self.time_spent_in_current_queue = 0
        self.wait_time_in_ready_queue = 0
        self.active_thread_idx = 0

class SchedulerSim:
    def __init__(self, processes):
        self.original_processes = processes
        self.processes = []
        self.reset()

    def reset(self):
        self.processes = [copy.deepcopy(p) for p in self.original_processes]
        for p in self.processes:
            p.reset()
        self.time = 0
        self.finished_processes = []
        self.gantt_chart = []
        self.ready_queue = []
        self.blocked_queue = []
        self.active_process = None

    def get_process_by_pid(self, pid):
        for p in self.processes:
            if p.pid == pid:
                return p
        return None

    def run_simulation(self, algorithm="RR", quantum=2, aging_enabled=False):
        """
        Runs the full simulation for a selected algorithm and returns a step-by-step trace history.
        Algorithms: 'FCFS', 'SJF_NP', 'SJF_P', 'RR', 'PRIO_NP', 'PRIO_P', 'MLFQ'
        """
        self.reset()
        trace = []
        max_simulation_ticks = 100
        
        while (any(p.remaining_time > 0 for p in self.processes) or self.ready_queue or self.active_process) and self.time < max_simulation_ticks:
            # 1. Handle newly arriving processes
            arrived_this_tick = []
            for p in self.processes:
                if p.arrival_time == self.time:
                    self.ready_queue.append(p)
                    arrived_this_tick.append(p.pid)

            # Aging mechanic for Priority schedulers
            if aging_enabled and (algorithm in ["PRIO_NP", "PRIO_P"]):
                for p in self.ready_queue:
                    # Every tick in ready queue increases priority
                    p.priority += 1

            # 2. Scheduling Decisions
            event = ""
            context_switched = False

            if algorithm == "FCFS":
                if not self.active_process or self.active_process.remaining_time <= 0:
                    if self.ready_queue:
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Context Switch: {old_p.name if old_p else 'None'} -> {self.active_process.name}"

            elif algorithm == "SJF_NP":
                # Non-preemptive Shortest Job First
                if not self.active_process or self.active_process.remaining_time <= 0:
                    if self.ready_queue:
                        # Sort ready queue by burst time
                        self.ready_queue.sort(key=lambda x: x.burst_time)
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Context Switch (SJF): {old_p.name if old_p else 'None'} -> {self.active_process.name}"

            elif algorithm == "SJF_P":
                # Preemptive Shortest Job First (SRTF)
                if self.ready_queue:
                    self.ready_queue.sort(key=lambda x: x.remaining_time)
                    if not self.active_process or self.active_process.remaining_time <= 0:
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Context Switch (SRTF): {old_p.name if old_p else 'None'} -> {self.active_process.name}"
                    elif self.ready_queue[0].remaining_time < self.active_process.remaining_time:
                        # Preempt
                        old_p = self.active_process
                        self.ready_queue.append(old_p)
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Preempted: {old_p.name} (remaining: {old_p.remaining_time}) by {self.active_process.name} (remaining: {self.active_process.remaining_time})"

            elif algorithm == "RR":
                # Round Robin
                if not self.active_process or self.active_process.remaining_time <= 0:
                    if self.ready_queue:
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        self.active_process.time_spent_in_current_queue = 0
                        event = f"Context Switch: {old_p.name if old_p else 'None'} -> {self.active_process.name}"
                else:
                    # Check if quantum expired
                    if self.active_process.time_spent_in_current_queue >= quantum:
                        if self.ready_queue:
                            old_p = self.active_process
                            self.ready_queue.append(old_p)
                            self.active_process = self.ready_queue.pop(0)
                            context_switched = True
                            self.active_process.time_spent_in_current_queue = 0
                            event = f"Quantum Expired: {old_p.name} rotated, {self.active_process.name} scheduled"
                        else:
                            # Keep running but reset quantum
                            self.active_process.time_spent_in_current_queue = 0

            elif algorithm == "PRIO_NP":
                # Non-preemptive Priority (Higher number = Higher Priority)
                if not self.active_process or self.active_process.remaining_time <= 0:
                    if self.ready_queue:
                        self.ready_queue.sort(key=lambda x: x.priority, reverse=True)
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Context Switch (Prio): {old_p.name if old_p else 'None'} -> {self.active_process.name}"

            elif algorithm == "PRIO_P":
                # Preemptive Priority (Higher number = Higher Priority)
                if self.ready_queue:
                    self.ready_queue.sort(key=lambda x: x.priority, reverse=True)
                    if not self.active_process or self.active_process.remaining_time <= 0:
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Context Switch (Prio): {old_p.name if old_p else 'None'} -> {self.active_process.name}"
                    elif self.ready_queue[0].priority > self.active_process.priority:
                        # Preempt
                        old_p = self.active_process
                        self.ready_queue.append(old_p)
                        self.active_process = self.ready_queue.pop(0)
                        context_switched = True
                        event = f"Preempted: {old_p.name} (prio: {old_p.priority}) by {self.active_process.name} (prio: {self.active_process.priority})"

            elif algorithm == "MLFQ":
                # 3 queues: Q0 (RR q=2), Q1 (RR q=4), Q2 (FCFS)
                # First, do starvation mitigation (aging/promotion)
                # If a process sits in Q1 or Q2 for 15+ ticks, promote it
                for p in self.ready_queue:
                    p.wait_time_in_ready_queue += 1
                    if p.wait_time_in_ready_queue >= 15 and p.mlfq_queue_idx > 0:
                        p.mlfq_queue_idx -= 1
                        p.wait_time_in_ready_queue = 0
                        event = f"Starvation Boost: {p.name} promoted to Queue {p.mlfq_queue_idx}"

                # Re-sort ready queue based on queue index
                self.ready_queue.sort(key=lambda x: x.mlfq_queue_idx)

                # MLFQ Execution Decisions
                if not self.active_process or self.active_process.remaining_time <= 0:
                    if self.ready_queue:
                        old_p = self.active_process
                        self.active_process = self.ready_queue.pop(0)
                        self.active_process.time_spent_in_current_queue = 0
                        self.active_process.wait_time_in_ready_queue = 0
                        context_switched = True
                        event = f"MLFQ Schedule: {self.active_process.name} in Queue {self.active_process.mlfq_queue_idx}"
                else:
                    curr_q = self.active_process.mlfq_queue_idx
                    q_quantum = 2 if curr_q == 0 else (4 if curr_q == 1 else 999)
                    
                    # Demotion conditions
                    if self.active_process.time_spent_in_current_queue >= q_quantum:
                        old_p = self.active_process
                        # Demote if not already in lowest queue
                        if old_p.mlfq_queue_idx < 2:
                            old_p.mlfq_queue_idx += 1
                            event = f"MLFQ Demote: {old_p.name} used quantum in Q{curr_q}, demoted to Q{old_p.mlfq_queue_idx}"
                        else:
                            event = f"MLFQ Rotate: {old_p.name} completed quantum in Q2"

                        self.ready_queue.append(old_p)
                        self.active_process = self.ready_queue.pop(0)
                        self.active_process.time_spent_in_current_queue = 0
                        self.active_process.wait_time_in_ready_queue = 0
                        context_switched = True
                    
                    # Preemption condition: if a higher-priority queue process arrived
                    elif self.ready_queue and self.ready_queue[0].mlfq_queue_idx < self.active_process.mlfq_queue_idx:
                        old_p = self.active_process
                        self.ready_queue.append(old_p)
                        self.active_process = self.ready_queue.pop(0)
                        self.active_process.time_spent_in_current_queue = 0
                        self.active_process.wait_time_in_ready_queue = 0
                        context_switched = True
                        event = f"MLFQ Preemption: {old_p.name} (Q{old_p.mlfq_queue_idx}) preempted by Q{self.active_process.mlfq_queue_idx} arrival"

            # 3. Simulate Tick execution
            running_pid = -1
            running_name = "Idle"
            running_tid = "None"
            active_p_data = None

            if self.active_process and self.active_process.remaining_time > 0:
                running_pid = self.active_process.pid
                running_name = self.active_process.name
                
                # Dynamic active thread calculation (context-switching simulation between parent threads)
                t_count = self.active_process.thread_count
                t_idx = (self.time // 2) % t_count  # Change active thread every 2 ticks
                self.active_process.active_thread_idx = t_idx
                running_tid = self.active_process.threads[t_idx]

                # Metric calculation
                if self.active_process.start_time == -1:
                    self.active_process.start_time = self.time
                    self.active_process.response_time = self.time - self.active_process.arrival_time

                # Perform actual CPU burst work
                self.active_process.remaining_time -= 1
                self.active_process.time_spent_in_current_queue += 1

                # If completed this tick
                if self.active_process.remaining_time == 0:
                    self.active_process.end_time = self.time + 1
                    self.active_process.turnaround_time = self.active_process.end_time - self.active_process.arrival_time
                    self.active_process.waiting_time = self.active_process.turnaround_time - self.active_process.burst_time
                    self.finished_processes.append(self.active_process)
                    event = f"Process Completed: {self.active_process.name} finished at tick {self.time+1}"
                    # Active process cleared next cycle
                
                # Deep copy of active process state
                active_p_data = {
                    "pid": self.active_process.pid,
                    "name": self.active_process.name,
                    "priority": self.active_process.priority,
                    "remaining_time": self.active_process.remaining_time,
                    "active_thread": running_tid,
                    "queue_level": getattr(self.active_process, "mlfq_queue_idx", 0)
                }

            # Increment wait times for processes in the ready queue
            for p in self.ready_queue:
                p.waiting_time += 1

            # Compile tick snapshot
            tick_snapshot = {
                "tick": self.time,
                "running_pid": running_pid,
                "running_name": running_name,
                "running_tid": running_tid,
                "active_process": active_p_data,
                "ready_queue": [{"pid": p.pid, "name": p.name, "priority": p.priority, "mlfq_q": getattr(p, "mlfq_queue_idx", 0)} for p in self.ready_queue],
                "blocked_queue": [{"pid": p.pid, "name": p.name} for p in self.blocked_queue],
                "event": event,
                "arrived_pids": arrived_this_tick,
                "context_switched": context_switched,
                "metrics": self.calculate_current_metrics()
            }
            trace.append(tick_snapshot)

            # Move clock forward
            self.time += 1
            if self.active_process and self.active_process.remaining_time <= 0:
                self.active_process = None

        return trace

    def calculate_current_metrics(self):
        """
        Calculates system-wide average metrics for the finished processes.
        """
        if not self.finished_processes:
            return {"avg_waiting_time": 0, "avg_turnaround_time": 0, "cpu_utilization": 0}

        total_wait = sum(p.waiting_time for p in self.finished_processes)
        total_turnaround = sum(p.turnaround_time for p in self.finished_processes)
        
        # Calculate CPU utilization (running cycles / total elapsed time)
        # We can estimate CPU utilization as (Total Ticks - Idle Ticks) / Total Ticks
        active_ticks = sum(1 for p in self.gantt_chart if p != -1)
        utilization = 100.0
        if self.time > 0:
            idle_ticks = sum(1 for p in self.gantt_chart if p == -1)
            utilization = round(((self.time - idle_ticks) / self.time) * 100, 1)

        return {
            "avg_waiting_time": round(total_wait / len(self.finished_processes), 2),
            "avg_turnaround_time": round(total_turnaround / len(self.finished_processes), 2),
            "cpu_utilization": utilization,
            "finished_count": len(self.finished_processes)
        }
