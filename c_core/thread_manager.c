#include <stdio.h>
#include <stdlib.h>
#include "thread_manager.h"

const char* thread_state_to_string(ThreadState state) {
    switch (state) {
        case TSTATE_READY:      return "READY";
        case TSTATE_RUNNING:    return "RUNNING";
        case TSTATE_BLOCKED:    return "BLOCKED";
        case TSTATE_TERMINATED: return "TERMINATED";
        default:                return "UNKNOWN";
    }
}

TCB* create_thread(int tid, int parent_pid, int priority) {
    TCB* tcb = (TCB*)malloc(sizeof(TCB));
    if (!tcb) return NULL;

    tcb->tid = tid;
    tcb->parent_pid = parent_pid;
    tcb->state = TSTATE_READY;
    tcb->priority = priority;

    // Simulate stack allocation
    static int next_stack_pointer = 0x7FFF0000;
    tcb->stack_pointer = next_stack_pointer;
    next_stack_pointer -= 0x2000; // Stack grows down

    // Initialize register simulation
    for (int i = 0; i < THREAD_REGISTERS; i++) {
        tcb->registers[i] = 0;
    }

    printf("{\"event\": \"thread_created\", \"tid\": %d, \"parent_pid\": %d, \"priority\": %d, \"stack_pointer\": \"0x%X\"}\n",
           tcb->tid, tcb->parent_pid, tcb->priority, tcb->stack_pointer);
    fflush(stdout);

    return tcb;
}

void free_thread(TCB* tcb) {
    if (tcb) {
        printf("{\"event\": \"thread_freed\", \"tid\": %d, \"parent_pid\": %d}\n", tcb->tid, tcb->parent_pid);
        fflush(stdout);
        free(tcb);
    }
}

void update_thread_state(TCB* tcb, ThreadState new_state) {
    if (!tcb) return;

    ThreadState old_state = tcb->state;
    if (old_state == new_state) return;

    tcb->state = new_state;

    printf("{\"event\": \"thread_state_changed\", \"tid\": %d, \"parent_pid\": %d, \"old_state\": \"%s\", \"new_state\": \"%s\"}\n",
           tcb->tid, tcb->parent_pid, thread_state_to_string(old_state), thread_state_to_string(new_state));
    fflush(stdout);
}

void thread_context_switch(TCB* old_thread, TCB* new_thread) {
    int old_tid = old_thread ? old_thread->tid : -1;
    int new_tid = new_thread ? new_thread->tid : -1;
    
    // Simulate CPU register saving and restoring
    if (old_thread) {
        // Save current register simulation
        for (int i = 0; i < THREAD_REGISTERS; i++) {
            old_thread->registers[i] = rand() % 1000;
        }
        update_thread_state(old_thread, TSTATE_READY);
    }

    if (new_thread) {
        update_thread_state(new_thread, TSTATE_RUNNING);
    }

    // Educational context switch cost overhead simulation (e.g. 10 CPU cycles)
    printf("{\"event\": \"thread_context_switch\", \"old_tid\": %d, \"new_tid\": %d, \"overhead_cycles\": 10}\n",
           old_tid, new_tid);
    fflush(stdout);
}
