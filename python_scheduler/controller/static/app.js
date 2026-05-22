// EduOS-dekhani UI Orchestrator
document.addEventListener('DOMContentLoaded', () => {
    // UI Elements Selection
    const algoSelect = document.getElementById('algo-select');
    const quantumGroup = document.getElementById('quantum-group');
    const quantumInput = document.getElementById('quantum-input');
    const agingGroup = document.getElementById('aging-group');
    const agingCheckbox = document.getElementById('aging-checkbox');
    
    const btnRun = document.getElementById('btn-run');
    const btnStep = document.getElementById('btn-step');
    const btnReset = document.getElementById('btn-reset');
    
    const tickCounter = document.getElementById('tick-counter');
    const coreModeBadge = document.getElementById('core-mode-badge');
    const simStatusBadge = document.getElementById('sim-status-badge');
    
    const cpuProcessName = document.getElementById('cpu-process-name');
    const cpuThreadName = document.getElementById('cpu-thread-name');
    const cpuMonitor = document.querySelector('.cpu-monitor');
    
    const statPid = document.getElementById('stat-pid');
    const statBurst = document.getElementById('stat-burst');
    const statPriority = document.getElementById('stat-priority');
    const mlfqQueueLevelRow = document.getElementById('mlfq-queue-level-row');
    const statMlfqQ = document.getElementById('stat-mlfq-q');
    
    const metricWait = document.getElementById('metric-wait');
    const metricTurnaround = document.getElementById('metric-turnaround');
    const metricUtil = document.getElementById('metric-util');
    
    const readyQueueContainer = document.getElementById('ready-queue-container');
    const blockedQueueContainer = document.getElementById('blocked-queue-container');
    const ganttChartContainer = document.getElementById('gantt-chart-container');
    
    // IPC elements
    const shmLockStatus = document.getElementById('shm-lock-status');
    const shmLockOwner = document.getElementById('shm-lock-owner');
    const shmContentText = document.getElementById('shm-content-text');
    const ipcPid = document.getElementById('ipc-pid');
    const ipcShmPayload = document.getElementById('ipc-shm-payload');
    const ipcMqPayload = document.getElementById('ipc-mq-payload');
    const mqListContainer = document.getElementById('mq-list-container');
    
    const btnShmLock = document.getElementById('btn-shm-lock');
    const btnShmUnlock = document.getElementById('btn-shm-unlock');
    const btnShmWrite = document.getElementById('btn-shm-write');
    const btnShmRead = document.getElementById('btn-shm-read');
    const btnMqSend = document.getElementById('btn-mq-send');
    const btnMqRecv = document.getElementById('btn-mq-recv');
    
    const terminalView = document.getElementById('terminal-view');

    // App state
    let lastRenderedTick = -1;
    let knownLogLinesCount = 0;
    let trackingGantt = [];

    // Algorithm change handler
    algoSelect.addEventListener('change', () => {
        const selected = algoSelect.value;
        // Quantum display conditions
        if (selected === 'RR' || selected === 'MLFQ') {
            quantumGroup.style.display = 'flex';
        } else {
            quantumGroup.style.display = 'none';
        }
        
        // Aging display conditions
        if (selected === 'PRIO_NP' || selected === 'PRIO_P') {
            agingGroup.style.display = 'flex';
        } else {
            agingGroup.style.display = 'none';
        }

        // Reset display conditions for statistics indicators
        if (selected === 'MLFQ') {
            mlfqQueueLevelRow.style.display = 'flex';
        } else {
            mlfqQueueLevelRow.style.display = 'none';
        }
    });

    // Handle Start / Run Simulation
    btnRun.addEventListener('click', async () => {
        const payload = {
            algorithm: algoSelect.value,
            quantum: parseInt(quantumInput.value),
            aging: agingCheckbox.checked
        };

        try {
            const res = await fetch('/api/run', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            
            // Log success to terminal
            injectTerminalLine(`[CONTROLLER] loaded processes and compiled simulation trace (${algoSelect.value})`, 'cmd-injected');
            btnStep.disabled = false;
            lastRenderedTick = -1;
            trackingGantt = [];
            ganttChartContainer.innerHTML = '';
            
            fetchState();
        } catch (e) {
            console.error(e);
            injectTerminalLine('[ERROR] Failed to run simulation backend', 'event-error');
        }
    });

    // Step tick
    btnStep.addEventListener('click', async () => {
        try {
            const res = await fetch('/api/step', { method: 'POST' });
            const data = await res.json();
            if (data.status === 'success') {
                fetchState();
            } else {
                injectTerminalLine(`[SYSTEM] ${data.message}`, 'event-warning');
            }
        } catch (e) {
            console.error(e);
        }
    });

    // Reset Simulation
    btnReset.addEventListener('click', async () => {
        try {
            const res = await fetch('/api/reset', { method: 'POST' });
            const data = await res.json();
            injectTerminalLine(`[SYSTEM] Simulation reset. Loaded default structures.`, 'event-info');
            btnStep.disabled = true;
            lastRenderedTick = -1;
            trackingGantt = [];
            ganttChartContainer.innerHTML = '<div class="empty-placeholder">Run a simulation step to populate trace timeline.</div>';
            
            fetchState();
        } catch (e) {
            console.error(e);
        }
    });

    // IPC actions trigger
    const triggerIpcAction = async (action, payload) => {
        const pid = parseInt(ipcPid.value) || 1;
        try {
            const res = await fetch('/api/ipc_action', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ action, pid, payload })
            });
            const data = await res.json();
            if (data.events) {
                data.events.forEach(ev => {
                    logCoreEventToTerminal(ev, true);
                });
            }
            fetchState();
        } catch (e) {
            console.error(e);
        }
    };

    btnShmLock.addEventListener('click', () => triggerIpcAction('lock'));
    btnShmUnlock.addEventListener('click', () => triggerIpcAction('unlock'));
    btnShmWrite.addEventListener('click', () => triggerIpcAction('shm_write', ipcShmPayload.value));
    btnShmRead.addEventListener('click', () => triggerIpcAction('shm_read'));
    btnMqSend.addEventListener('click', () => triggerIpcAction('mq_send', ipcMqPayload.value));
    btnMqRecv.addEventListener('click', () => triggerIpcAction('mq_recv'));

    // Fetch state polling
    const fetchState = async () => {
        try {
            const res = await fetch('/api/state');
            const state = await res.json();
            renderUI(state);
        } catch (e) {
            console.error(e);
        }
    };

    // Render UI State
    const renderUI = (state) => {
        // 1. Core mode Badge
        if (state.is_emulated) {
            coreModeBadge.textContent = '🔌 Python Emulator Fallback';
            coreModeBadge.className = 'badge badge-warning';
        } else {
            coreModeBadge.textContent = '⚡ C-Subprocess Core';
            coreModeBadge.className = 'badge badge-success';
        }

        // 2. Sim status badge
        if (state.is_finished) {
            simStatusBadge.textContent = 'Finished';
            simStatusBadge.className = 'badge badge-secondary';
            btnStep.disabled = true;
        } else if (state.is_running) {
            simStatusBadge.textContent = 'Active';
            simStatusBadge.className = 'badge badge-active';
        } else {
            simStatusBadge.textContent = 'Idle';
            simStatusBadge.className = 'badge badge-secondary';
        }

        // 3. Ticks
        tickCounter.textContent = `${state.current_tick} / ${state.total_ticks}`;

        // 4. CPU Active core
        const snap = state.snapshot;
        if (state.is_running && snap && snap.running_pid > 0) {
            cpuProcessName.textContent = snap.running_name;
            cpuThreadName.textContent = snap.running_tid;
            cpuMonitor.classList.add('cpu-running');
            
            statPid.textContent = snap.running_pid;
            statBurst.textContent = snap.active_process ? snap.active_process.remaining_time : '-';
            statPriority.textContent = snap.active_process ? snap.active_process.priority : '-';

            if (state.algorithm === 'MLFQ' && snap.active_process) {
                mlfqQueueLevelRow.style.display = 'flex';
                statMlfqQ.textContent = `Q${snap.active_process.queue_level}`;
            } else {
                mlfqQueueLevelRow.style.display = 'none';
            }
        } else {
            cpuProcessName.textContent = 'Idle';
            cpuThreadName.textContent = 'No active thread';
            cpuMonitor.classList.remove('cpu-running');
            
            statPid.textContent = '-';
            statBurst.textContent = '-';
            statPriority.textContent = '-';
            mlfqQueueLevelRow.style.display = 'none';
        }

        // 5. Metrics
        if (snap && snap.metrics) {
            metricWait.textContent = snap.metrics.avg_waiting_time;
            metricTurnaround.textContent = snap.metrics.avg_turnaround_time;
            metricUtil.textContent = `${snap.metrics.cpu_utilization}%`;
        }

        // 6. Ready Queues
        if (snap && snap.ready_queue && snap.ready_queue.length > 0) {
            readyQueueContainer.innerHTML = '';
            snap.ready_queue.forEach(p => {
                const node = document.createElement('div');
                node.className = `pcb-node`;
                
                let extra = `Prio: ${p.priority}`;
                if (state.algorithm === 'MLFQ') {
                    extra = `Queue: Q${p.mlfq_q}`;
                }

                node.innerHTML = `
                    <div class="pcb-pid">${p.pid}</div>
                    <span class="pcb-name">${p.name}</span>
                    <span class="pcb-meta">(${extra})</span>
                `;
                readyQueueContainer.appendChild(node);
            });
        } else {
            readyQueueContainer.innerHTML = '<span class="empty-placeholder">Ready Queue is Empty</span>';
        }

        // 7. Blocked queue
        if (snap && snap.blocked_queue && snap.blocked_queue.length > 0) {
            blockedQueueContainer.innerHTML = '';
            snap.blocked_queue.forEach(p => {
                const node = document.createElement('div');
                node.className = 'pcb-node';
                node.style.borderColor = 'var(--accent-coral)';
                node.style.background = 'rgba(255, 42, 122, 0.1)';
                node.innerHTML = `
                    <div class="pcb-pid" style="background: var(--accent-coral)">${p.pid}</div>
                    <span class="pcb-name">${p.name}</span>
                    <span class="pcb-meta">(Blocked)</span>
                `;
                blockedQueueContainer.appendChild(node);
            });
        } else {
            blockedQueueContainer.innerHTML = '<span class="empty-placeholder">Blocked Queue is Empty</span>';
        }

        // 8. Gantt Chart timeline update
        if (state.current_tick > 0 && state.current_tick !== lastRenderedTick) {
            lastRenderedTick = state.current_tick;
            
            // Build current block
            const currentSnap = state.snapshot;
            if (currentSnap) {
                const stepIdx = state.current_tick - 1;
                if (!trackingGantt.includes(stepIdx)) {
                    trackingGantt.push(stepIdx);
                    
                    if (ganttChartContainer.querySelector('.empty-placeholder')) {
                        ganttChartContainer.innerHTML = '';
                    }

                    const block = document.createElement('div');
                    const pid = currentSnap.running_pid;
                    let variantClass = 'g-idle';
                    let label = 'Idle';

                    if (pid > 0) {
                        variantClass = `g-p${pid}`;
                        label = currentSnap.running_name;
                    }

                    block.className = `gantt-block ${variantClass}`;
                    block.innerHTML = `
                        <span class="gantt-proc">${label}</span>
                        <span class="gantt-tick">${stepIdx}</span>
                    `;
                    ganttChartContainer.appendChild(block);
                    
                    // Auto-scroll Gantt container to follow timeline
                    ganttChartContainer.scrollLeft = ganttChartContainer.scrollWidth;
                }
            }
        }

        // 9. IPC states
        // Shared memory locks
        if (state.shm_locked) {
            shmLockStatus.textContent = 'LOCKED';
            shmLockStatus.className = 'lock-tag lock-locked';
            shmLockOwner.textContent = `Owner PID: ${state.shm_owner}`;
        } else {
            shmLockStatus.textContent = 'UNLOCKED';
            shmLockStatus.className = 'lock-tag lock-unlocked';
            shmLockOwner.textContent = 'Owner: None';
        }
        shmContentText.textContent = state.shm_data || 'Empty Shared Memory';

        // Message queues
        if (state.mq_messages && state.mq_messages.length > 0) {
            mqListContainer.innerHTML = '';
            state.mq_messages.forEach(m => {
                const item = document.createElement('div');
                item.className = 'mq-item';
                item.innerHTML = `
                    <span class="mq-sender">PID ${m.sender}</span>
                    <span class="mq-body">${m.content}</span>
                `;
                mqListContainer.appendChild(item);
            });
        } else {
            mqListContainer.innerHTML = '<span class="empty-placeholder">Queue is Empty</span>';
        }

        // 10. Core log terminal updates
        if (state.logs && state.logs.length > knownLogLinesCount) {
            // Render only newly added logs
            for (let i = knownLogLinesCount; i < state.logs.length; i++) {
                logCoreEventToTerminal(state.logs[i]);
            }
            knownLogLinesCount = state.logs.length;
        } else if (state.logs && state.logs.length === 0) {
            terminalView.innerHTML = '<div class="terminal-line system-line">[SYSTEM] Terminal logs cleared. Ready...</div>';
            knownLogLinesCount = 0;
        }
    };

    // Log Formatter inside Dashboard terminal shell
    const logCoreEventToTerminal = (ev, isInjected = false) => {
        const line = document.createElement('div');
        line.className = 'terminal-line';
        
        const timestamp = new Date().toLocaleTimeString();
        const prefix = `[${timestamp}] `;
        
        let msg = '';
        let typeClass = 'event-info';

        const event = ev.event;

        if (isInjected) {
            line.classList.add('cmd-injected');
        }

        switch(event) {
            case 'ipc_initialized':
                msg = `System Initialized: low-level IPC shared memory, message queues, and ring pipes flushed.`;
                typeClass = 'system-line';
                break;
            case 'process_created':
                msg = `Process Spawn: Created ${ev.name} (PID: ${ev.pid}) Prio: ${ev.priority} Mem Bounds: [${ev.memory_base} - ${ev.memory_limit}] Burst: ${ev.burst_time}s`;
                typeClass = 'event-success';
                break;
            case 'process_state_changed':
                msg = `PCB state change: PID ${ev.pid} (${ev.name}) transitioned ${ev.old_state} ➔ ${ev.new_state}`;
                if (ev.new_state === 'RUNNING') typeClass = 'event-success';
                else if (ev.new_state === 'BLOCKED') typeClass = 'event-warning';
                else typeClass = 'system-line';
                break;
            case 'thread_created':
                msg = `TCB Allocate: Spawned thread TID ${ev.tid} for Parent PID ${ev.parent_pid} (Stack Pointer: ${ev.stack_pointer})`;
                typeClass = 'event-info';
                break;
            case 'thread_state_changed':
                msg = `TCB state change: TID ${ev.tid} (Parent PID: ${ev.parent_pid}) transitioned ${ev.old_state} ➔ ${ev.new_state}`;
                typeClass = 'system-line';
                break;
            case 'thread_context_switch':
                msg = `🔄 Context Switch overhead: Swapped active registers out. Yielded TID ${ev.old_tid} ➔ Scheduled TID ${ev.new_tid} | Cost: ${ev.overhead_cycles} cycles`;
                typeClass = 'event-warning';
                break;
            case 'shm_locked':
                msg = `🔒 Mutex sync: Process PID ${ev.pid} successfully ACQUIRED Shared Memory lock.`;
                typeClass = 'event-success';
                break;
            case 'shm_unlocked':
                msg = `🔓 Mutex sync: Process PID ${ev.pid} RELEASED Shared Memory lock.`;
                typeClass = 'event-info';
                break;
            case 'shm_lock_failed':
                msg = `❌ Semaphore BLOCK: PID ${ev.pid} failed to acquire lock. Mutex currently held by PID ${ev.owner_pid}. Reason: ${ev.reason}`;
                typeClass = 'event-error';
                break;
            case 'shm_written':
                msg = `📝 Memory Mutation: PID ${ev.pid} wrote string "${ev.content}" into Shared segment.`;
                typeClass = 'event-success';
                break;
            case 'shm_read':
                msg = `🔍 Memory Query: PID ${ev.pid} read string "${ev.content}" from Shared segment.`;
                typeClass = 'event-info';
                break;
            case 'shm_warning_unprotected_write':
                msg = `⚠️ Race Condition! Unprotected Shared Memory Write: Process PID ${ev.pid} mutated memory WITHOUT acquiring mutex lock first! Current owner: ${ev.owner_pid >= 0 ? 'PID ' + ev.owner_pid : 'None'}. Memory corruption risk!`;
                typeClass = 'event-warning';
                break;
            case 'mq_sent':
                msg = `✉️ MQ Send: Process PID ${ev.sender_pid} placed packet "${ev.content}" into circular queue. Buffer occupancy: ${ev.queue_count}/8`;
                typeClass = 'event-success';
                break;
            case 'mq_received':
                msg = `✉️ MQ Recv: Process PID ${ev.receiver_pid} read packet "${ev.content}" sent by PID ${ev.sender_pid}. Buffer occupancy: ${ev.queue_count}/8`;
                typeClass = 'event-info';
                break;
            case 'mq_send_failed':
                msg = `❌ MQ Block: PID ${ev.sender_pid} send block. Reason: ${ev.reason}`;
                typeClass = 'event-error';
                break;
            case 'mq_recv_failed':
                msg = `❌ MQ Block: PID ${ev.receiver_pid} read block. Reason: ${ev.reason}`;
                typeClass = 'event-error';
                break;
            case 'pipe_written':
                msg = `📥 Pipe Stream: PID ${ev.pid} streamed stream block "${ev.content}" into unidirectional buffer. Buffer bytes: ${ev.pipe_count}`;
                typeClass = 'event-success';
                break;
            case 'pipe_read':
                msg = `📤 Pipe Stream: PID ${ev.pid} drained stream block "${ev.content}" from unidirectional buffer. Remaining: ${ev.pipe_count}`;
                typeClass = 'event-info';
                break;
            case 'error':
                msg = `🚨 Core error: ${ev.message}`;
                typeClass = 'event-error';
                break;
            default:
                msg = JSON.stringify(ev);
        }

        line.className = `terminal-line ${typeClass}`;
        line.innerHTML = `${prefix}${msg}`;
        terminalView.appendChild(line);

        // Keep scroll at bottom
        terminalView.scrollTop = terminalView.scrollHeight;
    };

    const injectTerminalLine = (text, typeClass) => {
        const line = document.createElement('div');
        const timestamp = new Date().toLocaleTimeString();
        line.className = `terminal-line ${typeClass}`;
        line.innerHTML = `[${timestamp}] ${text}`;
        terminalView.appendChild(line);
        terminalView.scrollTop = terminalView.scrollHeight;
    };

    // Initial state fetch and setup loop
    fetchState();
    // Poll every 350ms to keep graphs lively
    setInterval(fetchState, 350);
});
