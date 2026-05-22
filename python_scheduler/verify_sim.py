import sys
import os
import unittest

# Ensure parent directory is in path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from scheduler_sim import SchedulerSim, ProcessSim
from controller.main_controller import CCoreEmulator

class TestSchedulerAlgorithms(unittest.TestCase):
    def setUp(self):
        # Create standard educational process workload
        # P1: Arrival=0, Burst=8, Priority=2
        # P2: Arrival=1, Burst=4, Priority=4
        # P3: Arrival=2, Burst=9, Priority=1
        self.procs = [
            ProcessSim(1, "P1", 0, 8, 2, 1),
            ProcessSim(2, "P2", 1, 4, 4, 1),
            ProcessSim(3, "P3", 2, 9, 1, 1)
        ]
        self.scheduler = SchedulerSim(self.procs)

    def test_fcfs_scheduler(self):
        trace = self.scheduler.run_simulation(algorithm="FCFS")
        self.assertTrue(len(trace) > 0)
        
        # In FCFS:
        # P1 runs first (0 to 8)
        # P2 runs second (8 to 12)
        # P3 runs third (12 to 21)
        # Waiting times:
        # P1: 0 - 0 = 0
        # P2: 8 - 1 = 7
        # P3: 12 - 2 = 10
        # Avg waiting time: (0 + 7 + 10) / 3 = 5.67
        
        metrics = trace[-1]["metrics"]
        self.assertEqual(metrics["avg_waiting_time"], 5.67)
        self.assertEqual(metrics["avg_turnaround_time"], 12.67)

    def test_sjf_np_scheduler(self):
        # Non-preemptive Shortest Job First
        trace = self.scheduler.run_simulation(algorithm="SJF_NP")
        metrics = trace[-1]["metrics"]
        
        # P1 starts running at 0 (burst 8, ends at 8).
        # At tick 8, both P2 (burst 4) and P3 (burst 9) have arrived.
        # Shortest job is P2. P2 runs (8 to 12).
        # P3 runs last (12 to 21).
        # Same sequence as FCFS due to layout. Waiting time average should be 5.67.
        self.assertEqual(metrics["avg_waiting_time"], 5.67)

    def test_round_robin_scheduler(self):
        # Round Robin with Quantum = 2
        trace = self.scheduler.run_simulation(algorithm="RR", quantum=2)
        metrics = trace[-1]["metrics"]
        
        # Turnaround and Wait times under Round Robin
        self.assertTrue(metrics["avg_waiting_time"] > 0)
        self.assertTrue(metrics["avg_turnaround_time"] > 0)

class TestCCoreEmulator(unittest.TestCase):
    def setUp(self):
        self.emulator = CCoreEmulator()

    def test_process_lifecycle(self):
        # Create Process
        events = self.emulator.send_command("CREATE_PROCESS 1 P1 3 1024 8")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "process_created")
        self.assertEqual(events[0]["pid"], 1)

        # Update State
        events = self.emulator.send_command("UPDATE_PROCESS_STATE 1 RUNNING")
        self.assertEqual(events[0]["event"], "process_state_changed")
        self.assertEqual(events[0]["new_state"], "RUNNING")

    def test_shared_memory_mutex_protection(self):
        self.emulator.send_command("INIT_IPC")
        
        # Lock by Process 1
        events = self.emulator.send_command("SHM_LOCK 1")
        self.assertEqual(events[0]["event"], "shm_locked")
        self.assertEqual(events[0]["pid"], 1)

        # Lock attempt by Process 2 (should fail)
        events = self.emulator.send_command("SHM_LOCK 2")
        self.assertEqual(events[0]["event"], "shm_lock_failed")
        self.assertEqual(events[0]["owner_pid"], 1)

        # Unlock by Process 1
        events = self.emulator.send_command("SHM_UNLOCK 1")
        self.assertEqual(events[0]["event"], "shm_unlocked")

    def test_shared_memory_unprotected_write_warning(self):
        self.emulator.send_command("INIT_IPC")
        
        # Mutate without holding lock
        events = self.emulator.send_command("SHM_WRITE 2 Hello_Unprotected")
        
        # Check warning event is triggered
        has_warning = any(e["event"] == "shm_warning_unprotected_write" for e in events)
        has_write = any(e["event"] == "shm_written" for e in events)
        self.assertTrue(has_warning)
        self.assertTrue(has_write)

if __name__ == "__main__":
    print("\n=======================================================")
    print(" Running Automated Verification Suite for EduOS-dekhani")
    print("=======================================================\n")
    
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    if result.wasSuccessful():
        print("\n[SUCCESS] ALL TESTS PASSED SUCCESSFULLY! OS SIMULATION IS VERIFIED FOR CORRECTNESS.")
        sys.exit(0)
    else:
        print("\n❌ TEST FAILURE ENCOUNTERED.")
        sys.exit(1)
