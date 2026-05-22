import os
import sys
import json
import csv
import subprocess
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler

# Import scheduler simulator from parent directory
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from scheduler_sim import SchedulerSim, ProcessSim

PORT = 8000

# Global Simulation state
class GlobalState:
    def __init__(self):
        self.lock = threading.Lock()
        self.scheduler = None
        self.trace = []
        self.current_tick = 0
        self.algorithm = "RR"
        self.quantum = 2
        self.aging = False
        self.c_core_logs = []
        self.running = False
        self.shm_data = "Empty Shared Memory"
        self.shm_owner = -1
        self.shm_locked = False
        self.mq_messages = []
        self.pipe_buffer = ""
        self.compiled = False
        self.use_emulator = True
        self.c_process = None

sim_state = GlobalState()

# Pure Python C-Core Emulator (Fallback when C compiler is missing)
class CCoreEmulator:
    def __init__(self):
        self.pcbs = {}
        self.tcbs = {}
        self.shm_data = "Empty Shared Memory"
        self.shm_locked = False
        self.shm_owner = -1
        self.mq = []
        self.pipe_buffer = []
        self.next_mem_base = 0x1000

    def send_command(self, cmd_line):
        cmd_line = cmd_line.strip()
        if not cmd_line:
            return []

        tokens = cmd_line.split()
        cmd = tokens[0]
        events = []

        if cmd == "INIT_IPC":
            self.shm_data = "Empty Shared Memory"
            self.shm_locked = False
            self.shm_owner = -1
            self.mq = []
            self.pipe_buffer = []
            events.append({"event": "ipc_initialized"})

        elif cmd == "CREATE_PROCESS":
            pid = int(tokens[1])
            name = tokens[2]
            priority = int(tokens[3])
            mem_size = int(tokens[4])
            burst_time = int(tokens[5])

            mem_base = self.next_mem_base
            mem_limit = mem_base + mem_size
            self.next_mem_base += mem_size + 0x100

            self.pcbs[pid] = {
                "pid": pid, "name": name, "priority": priority, "state": "READY",
                "mem_base": mem_base, "mem_limit": mem_limit, "burst_time": burst_time,
                "remaining_time": burst_time, "thread_count": 0
            }
            events.append({
                "event": "process_created", "pid": pid, "name": name, "priority": priority,
                "memory_base": f"0x{mem_base:X}", "memory_limit": f"0x{mem_limit:X}", "burst_time": burst_time
            })

        elif cmd == "UPDATE_PROCESS_STATE":
            pid = int(tokens[1])
            state_str = tokens[2]
            if pid in self.pcbs:
                old_state = self.pcbs[pid]["state"]
                self.pcbs[pid]["state"] = state_str
                events.append({
                    "event": "process_state_changed", "pid": pid, "name": self.pcbs[pid]["name"],
                    "old_state": old_state, "new_state": state_str
                })

        elif cmd == "CREATE_THREAD":
            tid = int(tokens[1])
            parent_pid = int(tokens[2])
            priority = int(tokens[3])

            if parent_pid in self.pcbs:
                self.pcbs[parent_pid]["thread_count"] += 1
                self.tcbs[tid] = {
                    "tid": tid, "parent_pid": parent_pid, "priority": priority, "state": "READY"
                }
                events.append({
                    "event": "thread_created", "tid": tid, "parent_pid": parent_pid,
                    "priority": priority, "stack_pointer": f"0x{0x7FFF0000 - tid*0x2000:X}"
                })

        elif cmd == "SWITCH_THREAD":
            old_tid = int(tokens[1])
            new_tid = int(tokens[2])

            if old_tid in self.tcbs:
                self.tcbs[old_tid]["state"] = "READY"
                events.append({
                    "event": "thread_state_changed", "tid": old_tid,
                    "parent_pid": self.tcbs[old_tid]["parent_pid"], "old_state": "RUNNING", "new_state": "READY"
                })

            if new_tid in self.tcbs:
                self.tcbs[new_tid]["state"] = "RUNNING"
                events.append({
                    "event": "thread_state_changed", "tid": new_tid,
                    "parent_pid": self.tcbs[new_tid]["parent_pid"], "old_state": "READY", "new_state": "RUNNING"
                })

            events.append({
                "event": "thread_context_switch", "old_tid": old_tid, "new_tid": new_tid, "overhead_cycles": 10
            })

        elif cmd == "SHM_LOCK":
            pid = int(tokens[1])
            if self.shm_locked:
                if self.shm_owner != pid:
                    events.append({
                        "event": "shm_lock_failed", "pid": pid, "owner_pid": self.shm_owner,
                        "reason": "Mutex already held"
                    })
            else:
                self.shm_locked = True
                self.shm_owner = pid
                events.append({"event": "shm_locked", "pid": pid})

        elif cmd == "SHM_UNLOCK":
            pid = int(tokens[1])
            if not self.shm_locked:
                events.append({"event": "shm_unlock_failed", "pid": pid, "reason": "Not locked"})
            elif self.shm_owner != pid:
                events.append({
                    "event": "shm_unlock_failed", "pid": pid, "owner_pid": self.shm_owner,
                    "reason": "Cannot unlock lock held by another process"
                })
            else:
                self.shm_locked = False
                self.shm_owner = -1
                events.append({"event": "shm_unlocked", "pid": pid})

        elif cmd == "SHM_WRITE":
            pid = int(tokens[1])
            msg = " ".join(tokens[2:]) if len(tokens) > 2 else ""

            if not self.shm_locked or self.shm_owner != pid:
                events.append({"event": "shm_warning_unprotected_write", "pid": pid, "owner_pid": self.shm_owner})

            self.shm_data = msg
            events.append({"event": "shm_written", "pid": pid, "content": msg})

        elif cmd == "SHM_READ":
            pid = int(tokens[1])
            events.append({"event": "shm_read", "pid": pid, "content": self.shm_data})

        elif cmd == "MQ_SEND":
            pid = int(tokens[1])
            msg = " ".join(tokens[2:]) if len(tokens) > 2 else ""

            if len(self.mq) >= 8:
                events.append({"event": "mq_send_failed", "sender_pid": pid, "reason": "Queue is full"})
            else:
                self.mq.append({"sender_pid": pid, "content": msg})
                events.append({"event": "mq_sent", "sender_pid": pid, "content": msg, "queue_count": len(self.mq)})

        elif cmd == "MQ_RECV":
            pid = int(tokens[1])
            if not self.mq:
                events.append({"event": "mq_recv_failed", "receiver_pid": pid, "reason": "Queue is empty"})
            else:
                msg = self.mq.pop(0)
                events.append({
                    "event": "mq_received", "receiver_pid": pid, "sender_pid": msg["sender_pid"],
                    "content": msg["content"], "queue_count": len(self.mq)
                })

        elif cmd == "PIPE_WRITE":
            pid = int(tokens[1])
            msg = " ".join(tokens[2:]) if len(tokens) > 2 else ""
            self.pipe_buffer.extend(list(msg))
            events.append({"event": "pipe_written", "pid": pid, "content": msg, "pipe_count": len(self.pipe_buffer)})

        elif cmd == "PIPE_READ":
            pid = int(tokens[1])
            if not self.pipe_buffer:
                events.append({"event": "pipe_read_failed", "pid": pid, "reason": "Pipe empty"})
            else:
                read_len = min(len(self.pipe_buffer), 16)
                msg_list = [self.pipe_buffer.pop(0) for _ in range(read_len)]
                msg = "".join(msg_list)
                events.append({"event": "pipe_read", "pid": pid, "content": msg, "pipe_count": len(self.pipe_buffer)})

        return events

c_emulator = CCoreEmulator()

def load_initial_processes():
    csv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'sample_processes.csv'))
    processes = []
    try:
        with open(csv_path, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                processes.append(ProcessSim(
                    pid=int(row['PID']),
                    name=row['Name'],
                    arrival_time=int(row['ArrivalTime']),
                    burst_time=int(row['BurstTime']),
                    priority=int(row['Priority']),
                    thread_count=int(row['ThreadCount'])
                ))
    except Exception as e:
        print(f"Error loading CSV: {e}")
        # Default fallback
        processes = [
            ProcessSim(1, "P1", 0, 8, 2, 1),
            ProcessSim(2, "P2", 1, 4, 4, 2),
            ProcessSim(3, "P3", 2, 9, 1, 1),
            ProcessSim(4, "P4", 4, 5, 3, 3),
            ProcessSim(5, "P5", 6, 2, 5, 1)
        ]
    return processes

def build_c_core():
    # Attempt compilation
    c_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'c_core'))
    executable_name = "main_sim.exe" if sys.platform == "win32" else "main_sim"
    exec_path = os.path.join(c_dir, executable_name)

    if os.path.exists(exec_path):
        sim_state.compiled = True
        sim_state.use_emulator = False
        return True

    print("Attempting to compile C core...")
    try:
        # Cross-platform compiler invocation
        cmd = ["gcc", "-Wall", "-Wextra", "-std=c99", "-o", exec_path,
               os.path.join(c_dir, "process_manager.c"),
               os.path.join(c_dir, "thread_manager.c"),
               os.path.join(c_dir, "ipc_module.c"),
               os.path.join(c_dir, "main_sim.c")]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            print("C Core compiled successfully!")
            sim_state.compiled = True
            sim_state.use_emulator = False
            return True
        else:
            print(f"C Core compilation failed: {res.stderr}")
    except Exception as e:
        print(f"C compiler not found: {e}")
    
    print("WARNING: C Compiler missing. Falling back to Pure Python C-Core Emulator.")
    sim_state.compiled = False
    sim_state.use_emulator = True
    return False

def init_sim_state():
    with sim_state.lock:
        procs = load_initial_processes()
        sim_state.scheduler = SchedulerSim(procs)
        sim_state.trace = []
        sim_state.current_tick = 0
        sim_state.c_core_logs = []
        sim_state.running = False
        sim_state.shm_data = "Empty Shared Memory"
        sim_state.shm_owner = -1
        sim_state.shm_locked = False
        sim_state.mq_messages = []
        sim_state.pipe_buffer = ""

        # Initialize C Core / Emulator
        c_emulator.send_command("INIT_IPC")
        send_c_command("INIT_IPC")

        # Spawn all processes in core
        for p in procs:
            send_c_command(f"CREATE_PROCESS {p.pid} {p.name} {p.priority} 1024 {p.burst_time}")
            for i, thread_id in enumerate(p.threads):
                send_c_command(f"CREATE_THREAD {p.pid * 100 + i + 1} {p.pid} {p.priority}")

def start_subprocess():
    c_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'c_core'))
    executable_name = "main_sim.exe" if sys.platform == "win32" else "main_sim"
    exec_path = os.path.join(c_dir, executable_name)

    if not os.path.exists(exec_path):
        return None

    try:
        proc = subprocess.Popen(
            [exec_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1
        )
        return proc
    except Exception as e:
        print(f"Failed to start C Subprocess: {e}")
        return None

def send_c_command(cmd_str):
    """
    Sends a command to either the compiled C subprocess or falls back to the Python Emulator.
    """
    if sim_state.use_emulator:
        events = c_emulator.send_command(cmd_str)
        for ev in events:
            sim_state.c_core_logs.append(ev)
            # Update state parameters based on core events
            update_state_from_event(ev)
        return events

    # Launch subprocess if not running
    if not sim_state.c_process or sim_state.c_process.poll() is not None:
        sim_state.c_process = start_subprocess()

    if sim_state.c_process and sim_state.c_process.stdin:
        try:
            sim_state.c_process.stdin.write(cmd_str + "\n")
            sim_state.c_process.stdin.flush()
            
            # Read stdout output events. The C core prints 1 line of JSON per event
            # We will read lines until we don't block. Note: since our C core is
            # fully synchronous and outputs immediately, we can do a line-read.
            events = []
            while True:
                line = sim_state.c_process.stdout.readline()
                if not line:
                    break
                try:
                    ev = json.loads(line.strip())
                    events.append(ev)
                    sim_state.c_core_logs.append(ev)
                    update_state_from_event(ev)
                except Exception:
                    # Not standard JSON, or simulation log finished
                    break
                # C-core commands emit exactly one terminating action or we stop if line count settles.
                # In standard mode, a command usually prints 1-2 lines of JSON and flushes.
                # Let's break if we encounter certain events or buffer is empty.
                if "event" in ev:
                    # Break loop since we got the main event response
                    break
            return events
        except Exception as e:
            print(f"Subprocess IO Error: {e}")
            sim_state.use_emulator = True
            return send_c_command(cmd_str)
    else:
        sim_state.use_emulator = True
        return send_c_command(cmd_str)

def update_state_from_event(ev):
    event_type = ev.get("event")
    if event_type == "shm_written":
        sim_state.shm_data = ev.get("content", "")
    elif event_type == "shm_locked":
        sim_state.shm_locked = True
        sim_state.shm_owner = ev.get("pid", -1)
    elif event_type == "shm_unlocked":
        sim_state.shm_locked = False
        sim_state.shm_owner = -1
    elif event_type == "mq_sent":
        sim_state.mq_messages.append({"sender": ev.get("sender_pid"), "content": ev.get("content")})
    elif event_type == "mq_received":
        # Remove from queue
        content = ev.get("content")
        for m in sim_state.mq_messages:
            if m["content"] == content:
                sim_state.mq_messages.remove(m)
                break
    elif event_type == "pipe_written":
        sim_state.pipe_buffer += ev.get("content", "")
    elif event_type == "pipe_read":
        # Remove bytes read
        content = ev.get("content", "")
        sim_state.pipe_buffer = sim_state.pipe_buffer.replace(content, "", 1)

def execute_simulation_tick():
    """
    Executes a single step / tick of the scheduler, and syncs C core thread manager states.
    """
    if sim_state.current_tick >= len(sim_state.trace):
        return False

    snapshot = sim_state.trace[sim_state.current_tick]
    
    # Sync with C-core
    # 1. Update running/ready process states in C core
    for p in sim_state.scheduler.processes:
        if p.pid == snapshot["running_pid"]:
            send_c_command(f"UPDATE_PROCESS_STATE {p.pid} RUNNING")
        elif p.pid in [rp["pid"] for rp in snapshot["ready_queue"]]:
            send_c_command(f"UPDATE_PROCESS_STATE {p.pid} READY")
        elif p.remaining_time <= 0:
            send_c_command(f"UPDATE_PROCESS_STATE {p.pid} TERMINATED")

    # 2. Context switches
    if snapshot["context_switched"] and sim_state.current_tick > 0:
        prev_snap = sim_state.trace[sim_state.current_tick - 1]
        old_tid = int(prev_snap["running_pid"] * 100 + 1) if prev_snap["running_pid"] > 0 else -1
        new_tid = int(snapshot["running_pid"] * 100 + 1) if snapshot["running_pid"] > 0 else -1
        send_c_command(f"SWITCH_THREAD {old_tid} {new_tid}")

    sim_state.current_tick += 1
    return True

# HTTP Web Server
class EduOSRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Override to suppress console pollution
        return

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        # Enable CORS
        origin = self.headers.get('Origin', '*')
        
        static_dir = os.path.abspath(os.path.dirname(__file__))
        path = self.path

        if path == "/" or path == "/index.html":
            file_path = os.path.join(static_dir, "templates", "index.html")
            self.serve_file(file_path, "text/html", origin)
        elif path == "/style.css":
            file_path = os.path.join(static_dir, "static", "style.css")
            self.serve_file(file_path, "text/css", origin)
        elif path == "/app.js":
            file_path = os.path.join(static_dir, "static", "app.js")
            self.serve_file(file_path, "application/javascript", origin)
        elif path == "/api/state":
            self.serve_json_state(origin)
        else:
            self.send_error(404, "File Not Found")

    def do_POST(self):
        origin = self.headers.get('Origin', '*')
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length).decode('utf-8')
        
        data = {}
        if post_data:
            try:
                data = json.loads(post_data)
            except Exception:
                pass

        path = self.path
        response_body = {"status": "success"}

        if path == "/api/run":
            algorithm = data.get("algorithm", "RR")
            quantum = int(data.get("quantum", 2))
            aging = bool(data.get("aging", False))

            with sim_state.lock:
                sim_state.algorithm = algorithm
                sim_state.quantum = quantum
                sim_state.aging = aging
                
                # Pre-calculate full trace in python scheduler
                sim_state.scheduler.reset()
                sim_state.trace = sim_state.scheduler.run_simulation(
                    algorithm=algorithm, quantum=quantum, aging_enabled=aging
                )
                sim_state.current_tick = 0
                sim_state.running = True
                sim_state.c_core_logs = []
                
                # Clear and reset core state
                c_emulator.send_command("INIT_IPC")
                send_c_command("INIT_IPC")
                for p in sim_state.scheduler.processes:
                    send_c_command(f"CREATE_PROCESS {p.pid} {p.name} {p.priority} 1024 {p.burst_time}")
                    for i, t_id in enumerate(p.threads):
                        send_c_command(f"CREATE_THREAD {p.pid * 100 + i + 1} {p.pid} {p.priority}")

            response_body["message"] = f"Simulation started with {algorithm}"

        elif path == "/api/step":
            with sim_state.lock:
                if sim_state.running:
                    success = execute_simulation_tick()
                    if not success:
                        sim_state.running = False
                        response_body["message"] = "Simulation completed"
                    else:
                        response_body["message"] = f"Step executed. Tick: {sim_state.current_tick}"
                else:
                    response_body["status"] = "error"
                    response_body["message"] = "Simulation is not active. Click run first."

        elif path == "/api/reset":
            init_sim_state()
            response_body["message"] = "Simulation reset to default"

        elif path == "/api/ipc_action":
            action = data.get("action")
            pid = int(data.get("pid", 1))
            payload = data.get("payload", "")

            cmd_map = {
                "lock": f"SHM_LOCK {pid}",
                "unlock": f"SHM_UNLOCK {pid}",
                "shm_write": f"SHM_WRITE {pid} {payload}",
                "shm_read": f"SHM_READ {pid}",
                "mq_send": f"MQ_SEND {pid} {payload}",
                "mq_recv": f"MQ_RECV {pid}",
                "pipe_write": f"PIPE_WRITE {pid} {payload}",
                "pipe_read": f"PIPE_READ {pid}"
            }

            if action in cmd_map:
                with sim_state.lock:
                    events = send_c_command(cmd_map[action])
                response_body["events"] = events
                response_body["message"] = f"IPC Action '{action}' triggered"
            else:
                response_body["status"] = "error"
                response_body["message"] = "Invalid IPC Action"

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', origin)
        self.end_headers()
        self.wfile.write(json.dumps(response_body).encode('utf-8'))

    def serve_file(self, file_path, content_type, origin):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Access-Control-Allow-Origin', origin)
            # Disable caching
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
            self.end_headers()
            self.wfile.write(content.encode('utf-8'))
        except Exception:
            self.send_error(404, "Static file missing")

    def serve_json_state(self, origin):
        with sim_state.lock:
            trace_len = len(sim_state.trace)
            finished = (sim_state.current_tick >= trace_len) if trace_len > 0 else False
            
            curr_snap = {}
            if trace_len > 0 and sim_state.current_tick > 0:
                idx = min(sim_state.current_tick - 1, trace_len - 1)
                curr_snap = sim_state.trace[idx]

            payload = {
                "algorithm": sim_state.algorithm,
                "quantum": sim_state.quantum,
                "aging": sim_state.aging,
                "current_tick": sim_state.current_tick,
                "total_ticks": trace_len,
                "is_running": sim_state.running,
                "is_finished": finished,
                "is_emulated": sim_state.use_emulator,
                "shm_data": sim_state.shm_data,
                "shm_owner": sim_state.shm_owner,
                "shm_locked": sim_state.shm_locked,
                "mq_messages": sim_state.mq_messages,
                "pipe_buffer": sim_state.pipe_buffer,
                "logs": sim_state.c_core_logs[-30:], # Last 30 events
                "snapshot": curr_snap
            }

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', origin)
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode('utf-8'))

def run_web_server():
    server = HTTPServer(('127.0.0.1', PORT), EduOSRequestHandler)
    print(f"\n=======================================================")
    print(f" EduOS-dekhani Visual Dashboard Server successfully running!")
    print(f" Open your browser and navigate to: http://127.0.0.1:{PORT}")
    print(f"=======================================================\n")
    server.serve_forever()

if __name__ == "__main__":
    build_c_core()
    init_sim_state()

    # Start HTTP server on background thread
    t = threading.Thread(target=run_web_server, daemon=True)
    t.start()

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping EduOS Simulation Server...")
        if sim_state.c_process:
            sim_state.c_process.terminate()
        sys.exit(0)
