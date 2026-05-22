#include <stdio.h>
#include <string.h>
#include "ipc_module.h"

static SharedMemory shm;
static MessageQueue mq;
static IPCPipe pipe_sub;

void init_ipc_subsystems() {
    // Clear shared memory
    memset(shm.data, 0, SHM_SIZE);
    shm.is_locked = 0;
    shm.owner_pid = -1;
    strcpy(shm.data, "Empty Shared Memory");

    // Clear Message Queue
    mq.head = 0;
    mq.tail = 0;
    mq.count = 0;

    // Clear Pipe
    memset(pipe_sub.data, 0, PIPE_SIZE);
    pipe_sub.write_ptr = 0;
    pipe_sub.read_ptr = 0;
    pipe_sub.count = 0;

    printf("{\"event\": \"ipc_initialized\"}\n");
    fflush(stdout);
}

// Shared Memory implementation
int shm_lock(int pid) {
    if (shm.is_locked) {
        if (shm.owner_pid != pid) {
            printf("{\"event\": \"shm_lock_failed\", \"pid\": %d, \"owner_pid\": %d, \"reason\": \"Mutex already held\"}\n", pid, shm.owner_pid);
            fflush(stdout);
            return 0;
        }
        return 1; // Already owns it
    }
    shm.is_locked = 1;
    shm.owner_pid = pid;
    printf("{\"event\": \"shm_locked\", \"pid\": %d}\n", pid);
    fflush(stdout);
    return 1;
}

int shm_unlock(int pid) {
    if (!shm.is_locked) {
        printf("{\"event\": \"shm_unlock_failed\", \"pid\": %d, \"reason\": \"Not locked\"}\n", pid);
        fflush(stdout);
        return 0;
    }
    if (shm.owner_pid != pid) {
        printf("{\"event\": \"shm_unlock_failed\", \"pid\": %d, \"owner_pid\": %d, \"reason\": \"Cannot unlock lock held by another process\"}\n", pid, shm.owner_pid);
        fflush(stdout);
        return 0;
    }
    shm.is_locked = 0;
    shm.owner_pid = -1;
    printf("{\"event\": \"shm_unlocked\", \"pid\": %d}\n", pid);
    fflush(stdout);
    return 1;
}

void shm_write(int pid, const char* data) {
    if (!shm.is_locked || shm.owner_pid != pid) {
        // Educational warning: Unprotected write leads to simulated race conditions / corruption
        printf("{\"event\": \"shm_warning_unprotected_write\", \"pid\": %d, \"owner_pid\": %d}\n", pid, shm.owner_pid);
        fflush(stdout);
    }
    
    strncpy(shm.data, data, SHM_SIZE - 1);
    shm.data[SHM_SIZE - 1] = '\0';
    
    printf("{\"event\": \"shm_written\", \"pid\": %d, \"content\": \"%s\"}\n", pid, shm.data);
    fflush(stdout);
}

void shm_read(int pid, char* buffer) {
    strncpy(buffer, shm.data, SHM_SIZE - 1);
    buffer[SHM_SIZE - 1] = '\0';
    
    printf("{\"event\": \"shm_read\", \"pid\": %d, \"content\": \"%s\"}\n", pid, buffer);
    fflush(stdout);
}

// Message Queue implementation
int mq_send(int sender_pid, const char* message) {
    if (mq.count >= MSG_QUEUE_CAPACITY) {
        printf("{\"event\": \"mq_send_failed\", \"sender_pid\": %d, \"reason\": \"Queue is full\"}\n", sender_pid);
        fflush(stdout);
        return 0;
    }

    IPCMessage* msg = &mq.messages[mq.tail];
    msg->sender_pid = sender_pid;
    strncpy(msg->data, message, MSG_DATA_SIZE - 1);
    msg->data[MSG_DATA_SIZE - 1] = '\0';

    mq.tail = (mq.tail + 1) % MSG_QUEUE_CAPACITY;
    mq.count++;

    printf("{\"event\": \"mq_sent\", \"sender_pid\": %d, \"content\": \"%s\", \"queue_count\": %d}\n", 
           sender_pid, msg->data, mq.count);
    fflush(stdout);
    return 1;
}

int mq_recv(int receiver_pid, char* buffer) {
    if (mq.count == 0) {
        printf("{\"event\": \"mq_recv_failed\", \"receiver_pid\": %d, \"reason\": \"Queue is empty\"}\n", receiver_pid);
        fflush(stdout);
        return 0;
    }

    IPCMessage* msg = &mq.messages[mq.head];
    strncpy(buffer, msg->data, MSG_DATA_SIZE - 1);
    buffer[MSG_DATA_SIZE - 1] = '\0';
    int sender_pid = msg->sender_pid;

    mq.head = (mq.head + 1) % MSG_QUEUE_CAPACITY;
    mq.count--;

    printf("{\"event\": \"mq_received\", \"receiver_pid\": %d, \"sender_pid\": %d, \"content\": \"%s\", \"queue_count\": %d}\n", 
           receiver_pid, sender_pid, buffer, mq.count);
    fflush(stdout);
    return 1;
}

// Pipe implementation
int pipe_write(int pid, const char* data) {
    int len = strlen(data);
    if (pipe_sub.count + len >= PIPE_SIZE) {
        printf("{\"event\": \"pipe_write_failed\", \"pid\": %d, \"reason\": \"Pipe buffer full\"}\n", pid);
        fflush(stdout);
        return 0;
    }

    for (int i = 0; i < len; i++) {
        pipe_sub.data[pipe_sub.write_ptr] = data[i];
        pipe_sub.write_ptr = (pipe_sub.write_ptr + 1) % PIPE_SIZE;
    }
    pipe_sub.count += len;

    printf("{\"event\": \"pipe_written\", \"pid\": %d, \"content\": \"%s\", \"pipe_count\": %d}\n", 
           pid, data, pipe_sub.count);
    fflush(stdout);
    return 1;
}

int pipe_read(int pid, char* buffer) {
    if (pipe_sub.count == 0) {
        printf("{\"event\": \"pipe_read_failed\", \"pid\": %d, \"reason\": \"Pipe empty\"}\n", pid);
        fflush(stdout);
        return 0;
    }

    int bytes_to_read = pipe_sub.count > (MSG_DATA_SIZE - 1) ? (MSG_DATA_SIZE - 1) : pipe_sub.count;
    for (int i = 0; i < bytes_to_read; i++) {
        buffer[i] = pipe_sub.data[pipe_sub.read_ptr];
        pipe_sub.read_ptr = (pipe_sub.read_ptr + 1) % PIPE_SIZE;
    }
    buffer[bytes_to_read] = '\0';
    pipe_sub.count -= bytes_to_read;

    printf("{\"event\": \"pipe_read\", \"pid\": %d, \"content\": \"%s\", \"pipe_count\": %d}\n", 
           pid, buffer, pipe_sub.count);
    fflush(stdout);
    return 1;
}
