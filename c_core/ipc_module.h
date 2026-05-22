#ifndef IPC_MODULE_H
#define IPC_MODULE_H

#define SHM_SIZE 1024
#define MSG_QUEUE_CAPACITY 8
#define MSG_DATA_SIZE 64
#define PIPE_SIZE 256

typedef struct {
    int sender_pid;
    char data[MSG_DATA_SIZE];
} IPCMessage;

typedef struct {
    IPCMessage messages[MSG_QUEUE_CAPACITY];
    int head;
    int tail;
    int count;
} MessageQueue;

typedef struct {
    char data[SHM_SIZE];
    int is_locked;
    int owner_pid;
} SharedMemory;

typedef struct {
    char data[PIPE_SIZE];
    int write_ptr;
    int read_ptr;
    int count;
} IPCPipe;

// Shared Memory simulation functions
void init_ipc_subsystems();
int shm_lock(int pid);
int shm_unlock(int pid);
void shm_write(int pid, const char* data);
void shm_read(int pid, char* buffer);

// Message Queue simulation functions
int mq_send(int sender_pid, const char* message);
int mq_recv(int receiver_pid, char* buffer);

// Pipe simulation functions
int pipe_write(int pid, const char* data);
int pipe_read(int pid, char* buffer);

#endif // IPC_MODULE_H
