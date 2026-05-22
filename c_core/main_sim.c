#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "process_manager.h"
#include "thread_manager.h"
#include "ipc_module.h"

#define MAX_PCBS 64
#define MAX_TCBS 128
#define CMD_BUFFER_SIZE 512

PCB* pcb_table[MAX_PCBS];
TCB* tcb_table[MAX_TCBS];

void init_tables() {
    for (int i = 0; i < MAX_PCBS; i++) pcb_table[i] = NULL;
    for (int i = 0; i < MAX_TCBS; i++) tcb_table[i] = NULL;
}

PCB* find_pcb(int pid) {
    for (int i = 0; i < MAX_PCBS; i++) {
        if (pcb_table[i] && pcb_table[i]->pid == pid) {
            return pcb_table[i];
        }
    }
    return NULL;
}

TCB* find_tcb(int tid) {
    for (int i = 0; i < MAX_TCBS; i++) {
        if (tcb_table[i] && tcb_table[i]->tid == tid) {
            return tcb_table[i];
        }
    }
    return NULL;
}

int main() {
    // Disable stdout buffering for real-time JSON stream sync
    setvbuf(stdout, NULL, _IONBF, 0);

    init_tables();
    init_ipc_subsystems();

    printf("{\"event\": \"sim_started\"}\n");
    fflush(stdout);

    char line[CMD_BUFFER_SIZE];
    while (fgets(line, sizeof(line), stdin)) {
        // Strip trailing newline characters
        line[strcspn(line, "\r\n")] = 0;

        if (strlen(line) == 0) continue;

        char command[64];
        if (sscanf(line, "%63s", command) != 1) continue;

        if (strcmp(command, "EXIT") == 0) {
            printf("{\"event\": \"sim_stopped\"}\n");
            break;
        } 
        else if (strcmp(command, "INIT_IPC") == 0) {
            init_ipc_subsystems();
        } 
        else if (strcmp(command, "CREATE_PROCESS") == 0) {
            int pid, priority, mem_size, burst;
            char name[64];
            if (sscanf(line, "CREATE_PROCESS %d %63s %d %d %d", &pid, name, &priority, &mem_size, &burst) == 5) {
                // Find empty PCB slot
                int placed = 0;
                for (int i = 0; i < MAX_PCBS; i++) {
                    if (pcb_table[i] == NULL) {
                        pcb_table[i] = create_process(pid, name, priority, mem_size, burst);
                        placed = 1;
                        break;
                    }
                }
                if (!placed) {
                    printf("{\"event\": \"error\", \"message\": \"PCB table overflow\"}\n");
                }
            } else {
                printf("{\"event\": \"error\", \"message\": \"Invalid CREATE_PROCESS args\"}\n");
            }
        } 
        else if (strcmp(command, "FREE_PROCESS") == 0) {
            int pid;
            if (sscanf(line, "FREE_PROCESS %d", &pid) == 1) {
                for (int i = 0; i < MAX_PCBS; i++) {
                    if (pcb_table[i] && pcb_table[i]->pid == pid) {
                        free_process(pcb_table[i]);
                        pcb_table[i] = NULL;
                        break;
                    }
                }
            }
        } 
        else if (strcmp(command, "UPDATE_PROCESS_STATE") == 0) {
            int pid;
            char state_str[64];
            if (sscanf(line, "UPDATE_PROCESS_STATE %d %63s", &pid, state_str) == 2) {
                PCB* pcb = find_pcb(pid);
                if (pcb) {
                    ProcessState new_state;
                    if (strcmp(state_str, "READY") == 0) new_state = STATE_READY;
                    else if (strcmp(state_str, "RUNNING") == 0) new_state = STATE_RUNNING;
                    else if (strcmp(state_str, "BLOCKED") == 0) new_state = STATE_BLOCKED;
                    else if (strcmp(state_str, "TERMINATED") == 0) new_state = STATE_TERMINATED;
                    else {
                        printf("{\"event\": \"error\", \"message\": \"Invalid process state string\"}\n");
                        continue;
                    }
                    update_process_state(pcb, new_state);
                } else {
                    printf("{\"event\": \"error\", \"message\": \"Process not found\"}\n");
                }
            }
        } 
        else if (strcmp(command, "PRINT_PCB") == 0) {
            int pid;
            if (sscanf(line, "PRINT_PCB %d", &pid) == 1) {
                PCB* pcb = find_pcb(pid);
                if (pcb) print_pcb_json(pcb);
                else printf("{\"event\": \"error\", \"message\": \"Process not found\"}\n");
            }
        } 
        else if (strcmp(command, "CREATE_THREAD") == 0) {
            int tid, parent_pid, priority;
            if (sscanf(line, "CREATE_THREAD %d %d %d", &tid, &parent_pid, &priority) == 3) {
                PCB* parent = find_pcb(parent_pid);
                if (parent) {
                    int placed = 0;
                    for (int i = 0; i < MAX_TCBS; i++) {
                        if (tcb_table[i] == NULL) {
                            tcb_table[i] = create_thread(tid, parent_pid, priority);
                            parent->thread_count++;
                            placed = 1;
                            break;
                        }
                    }
                    if (!placed) {
                        printf("{\"event\": \"error\", \"message\": \"TCB table overflow\"}\n");
                    }
                } else {
                    printf("{\"event\": \"error\", \"message\": \"Parent process not found\"}\n");
                }
            }
        } 
        else if (strcmp(command, "FREE_THREAD") == 0) {
            int tid;
            if (sscanf(line, "FREE_THREAD %d", &tid) == 1) {
                for (int i = 0; i < MAX_TCBS; i++) {
                    if (tcb_table[i] && tcb_table[i]->tid == tid) {
                        PCB* parent = find_pcb(tcb_table[i]->parent_pid);
                        if (parent) parent->thread_count--;
                        free_thread(tcb_table[i]);
                        tcb_table[i] = NULL;
                        break;
                    }
                }
            }
        } 
        else if (strcmp(command, "SWITCH_THREAD") == 0) {
            int old_tid, new_tid;
            if (sscanf(line, "SWITCH_THREAD %d %d", &old_tid, &new_tid) == 2) {
                TCB* old_t = find_tcb(old_tid);
                TCB* new_t = find_tcb(new_tid);
                if (new_t || old_t) {
                    thread_context_switch(old_t, new_t);
                } else {
                    printf("{\"event\": \"error\", \"message\": \"Threads not found for switch\"}\n");
                }
            }
        } 
        else if (strcmp(command, "SHM_LOCK") == 0) {
            int pid;
            if (sscanf(line, "SHM_LOCK %d", &pid) == 1) {
                shm_lock(pid);
            }
        } 
        else if (strcmp(command, "SHM_UNLOCK") == 0) {
            int pid;
            if (sscanf(line, "SHM_UNLOCK %d", &pid) == 1) {
                shm_unlock(pid);
            }
        } 
        else if (strcmp(command, "SHM_WRITE") == 0) {
            int pid;
            char msg[CMD_BUFFER_SIZE];
            // Read until pid, then copy the rest of the string
            char temp_cmd[64];
            if (sscanf(line, "%63s %d", temp_cmd, &pid) == 2) {
                // Find where the message text starts
                char* p = strchr(line, ' '); // after SHM_WRITE
                if (p) p = strchr(p + 1, ' '); // after pid
                if (p) {
                    p++; // skip space
                    strcpy(msg, p);
                } else {
                    strcpy(msg, "");
                }
                shm_write(pid, msg);
            }
        } 
        else if (strcmp(command, "SHM_READ") == 0) {
            int pid;
            char buffer[SHM_SIZE];
            if (sscanf(line, "SHM_READ %d", &pid) == 1) {
                shm_read(pid, buffer);
            }
        } 
        else if (strcmp(command, "MQ_SEND") == 0) {
            int pid;
            char msg[CMD_BUFFER_SIZE];
            char temp_cmd[64];
            if (sscanf(line, "%63s %d", temp_cmd, &pid) == 2) {
                char* p = strchr(line, ' ');
                if (p) p = strchr(p + 1, ' ');
                if (p) {
                    p++;
                    strcpy(msg, p);
                } else {
                    strcpy(msg, "");
                }
                mq_send(pid, msg);
            }
        } 
        else if (strcmp(command, "MQ_RECV") == 0) {
            int pid;
            char buffer[MSG_DATA_SIZE];
            if (sscanf(line, "MQ_RECV %d", &pid) == 1) {
                mq_recv(pid, buffer);
            }
        } 
        else if (strcmp(command, "PIPE_WRITE") == 0) {
            int pid;
            char msg[CMD_BUFFER_SIZE];
            char temp_cmd[64];
            if (sscanf(line, "%63s %d", temp_cmd, &pid) == 2) {
                char* p = strchr(line, ' ');
                if (p) p = strchr(p + 1, ' ');
                if (p) {
                    p++;
                    strcpy(msg, p);
                } else {
                    strcpy(msg, "");
                }
                pipe_write(pid, msg);
            }
        } 
        else if (strcmp(command, "PIPE_READ") == 0) {
            int pid;
            char buffer[PIPE_SIZE];
            if (sscanf(line, "PIPE_READ %d", &pid) == 1) {
                pipe_read(pid, buffer);
            }
        } 
        else {
            printf("{\"event\": \"error\", \"message\": \"Unknown command\"}\n");
        }
        fflush(stdout);
    }

    // Clean up
    for (int i = 0; i < MAX_PCBS; i++) {
        if (pcb_table[i]) free_process(pcb_table[i]);
    }
    for (int i = 0; i < MAX_TCBS; i++) {
        if (tcb_table[i]) free_thread(tcb_table[i]);
    }

    return 0;
}
