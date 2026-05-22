#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "process_manager.h"

const char* state_to_string(ProcessState state) {
    switch (state) {
        case STATE_READY:      return "READY";
        case STATE_RUNNING:    return "RUNNING";
        case STATE_BLOCKED:    return "BLOCKED";
        case STATE_TERMINATED: return "TERMINATED";
        default:               return "UNKNOWN";
    }
}

PCB* create_process(int pid, const char* name, int priority, int memory_size, int burst_time) {
    PCB* pcb = (PCB*)malloc(sizeof(PCB));
    if (!pcb) return NULL;

    pcb->pid = pid;
    strncpy(pcb->name, name, sizeof(pcb->name) - 1);
    pcb->name[sizeof(pcb->name) - 1] = '\0';
    pcb->state = STATE_READY;
    pcb->priority = priority;
    pcb->pc = 0;
    pcb->thread_count = 0;
    pcb->burst_time = burst_time;
    pcb->remaining_time = burst_time;

    // Simulate page allocation
    static int next_memory_base = 0x1000;
    pcb->memory_base = next_memory_base;
    pcb->memory_limit = next_memory_base + memory_size;
    next_memory_base += memory_size + 0x100; // offset spacing

    // Reset simulated registers
    for (int i = 0; i < MAX_REGISTERS; i++) {
        pcb->registers[i] = 0;
    }

    // Emit JSON for creation
    printf("{\"event\": \"process_created\", \"pid\": %d, \"name\": \"%s\", \"priority\": %d, \"memory_base\": \"0x%X\", \"memory_limit\": \"0x%X\", \"burst_time\": %d}\n",
           pcb->pid, pcb->name, pcb->priority, pcb->memory_base, pcb->memory_limit, pcb->burst_time);
    fflush(stdout);

    return pcb;
}

void free_process(PCB* pcb) {
    if (pcb) {
        printf("{\"event\": \"process_freed\", \"pid\": %d}\n", pcb->pid);
        fflush(stdout);
        free(pcb);
    }
}

void update_process_state(PCB* pcb, ProcessState new_state) {
    if (!pcb) return;
    
    ProcessState old_state = pcb->state;
    if (old_state == new_state) return;
    
    pcb->state = new_state;
    
    printf("{\"event\": \"process_state_changed\", \"pid\": %d, \"name\": \"%s\", \"old_state\": \"%s\", \"new_state\": \"%s\"}\n",
           pcb->pid, pcb->name, state_to_string(old_state), state_to_string(new_state));
    fflush(stdout);
}

void print_pcb_json(const PCB* pcb) {
    if (!pcb) return;
    
    printf("{\"event\": \"pcb_snapshot\", \"pid\": %d, \"name\": \"%s\", \"state\": \"%s\", \"priority\": %d, \"pc\": %d, \"memory_base\": \"0x%X\", \"memory_limit\": \"0x%X\", \"thread_count\": %d, \"remaining_time\": %d}\n",
           pcb->pid, pcb->name, state_to_string(pcb->state), pcb->priority, pcb->pc, 
           pcb->memory_base, pcb->memory_limit, pcb->thread_count, pcb->remaining_time);
    fflush(stdout);
}
