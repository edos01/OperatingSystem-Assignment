#ifndef PROCESS_MANAGER_H
#define PROCESS_MANAGER_H

#define MAX_REGISTERS 8

typedef enum {
    STATE_READY,
    STATE_RUNNING,
    STATE_BLOCKED,
    STATE_TERMINATED
} ProcessState;

typedef struct {
    int pid;
    char name[32];
    ProcessState state;
    int priority;
    int pc;
    int registers[MAX_REGISTERS];
    int memory_base;
    int memory_limit;
    int thread_count;
    int burst_time;
    int remaining_time;
} PCB;

// Function declarations
PCB* create_process(int pid, const char* name, int priority, int memory_size, int burst_time);
void free_process(PCB* pcb);
void update_process_state(PCB* pcb, ProcessState new_state);
void print_pcb_json(const PCB* pcb);
const char* state_to_string(ProcessState state);

#endif // PROCESS_MANAGER_H
