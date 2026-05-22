#ifndef THREAD_MANAGER_H
#define THREAD_MANAGER_H

#define THREAD_REGISTERS 4

typedef enum {
    TSTATE_READY,
    TSTATE_RUNNING,
    TSTATE_BLOCKED,
    TSTATE_TERMINATED
} ThreadState;

typedef struct {
    int tid;
    int parent_pid;
    ThreadState state;
    int priority;
    int stack_pointer;
    int registers[THREAD_REGISTERS];
} TCB;

// Function declarations
TCB* create_thread(int tid, int parent_pid, int priority);
void free_thread(TCB* tcb);
void update_thread_state(TCB* tcb, ThreadState new_state);
void thread_context_switch(TCB* old_thread, TCB* new_thread);
const char* thread_state_to_string(ThreadState state);

#endif // THREAD_MANAGER_H
