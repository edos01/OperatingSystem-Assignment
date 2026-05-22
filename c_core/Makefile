CC = gcc
CFLAGS = -Wall -Wextra -std=c99 -g
TARGET = main_sim

# On Windows, add .exe suffix
ifeq ($(OS),Windows_NT)
    TARGET_BIN = $(TARGET).exe
    RM = del /Q /F
else
    TARGET_BIN = $(TARGET)
    RM = rm -f
endif

OBJS = process_manager.o thread_manager.o ipc_module.o main_sim.o

all: $(TARGET_BIN)

$(TARGET_BIN): $(OBJS)
	$(CC) $(CFLAGS) -o $(TARGET_BIN) $(OBJS)

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	$(RM) $(OBJS) $(TARGET_BIN) 2>nul || true
