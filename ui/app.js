/**
 * ALBON PBR Monitor — Browser client
 * Connects to SSE for live telemetry, REST for commands.
 */

const API = '/api/v1';
let connected = false;
let lastHeartbeat = Date.now();
let heartbeatTimer = null;
let controlsEnabled = true;

console.log('🚀 ALBON PBR Monitor initialising...');

// --- SSE Connection ---

function connectSSE() {
    console.log('📡 Opening SSE connection to', `${API}/events`);
    const source = new EventSource(`${API}/events`);

    source.addEventListener('telemetry', (e) => {
        const reading = JSON.parse(e.data);
        console.log('📊 Telemetry received:', {
            ph: reading.sensors.ph.value,
            do: reading.sensors.dissolved_oxygen.value,
            temp: reading.sensors.temperature.value,
            turbidity: reading.sensors.turbidity.value,
        });
        renderSensors(reading.sensors);
    });

    source.addEventListener('state_change', (e) => {
        const snapshot = JSON.parse(e.data);
        console.log('🔄 State change received:', snapshot.actuators);
        renderActuators(snapshot.actuators);
    });

    source.addEventListener('heartbeat', () => {
        lastHeartbeat = Date.now();
        console.log('💓 Heartbeat received at', new Date().toISOString());
        if (!connected) setConnected(true);
    });

    source.addEventListener('alarm', (e) => {
        const alarm = JSON.parse(e.data);
        console.warn('🚨 ALARM:', alarm);
        showToast(alarm.message || 'Device alarm', 'error');
    });

    source.onopen = () => {
        console.log('✅ SSE connection opened');
        setConnected(true);
    };

    source.onerror = (e) => {
        console.error('❌ SSE connection error:', e);
        setConnected(false);
    };
}

// --- Connection Status ---

function setConnected(state) {
    connected = state;
    const el = document.getElementById('connection-status');
    if (state) {
        el.className = 'status connected';
        el.textContent = '● Connected';
        console.log('🟢 Connection status: CONNECTED');
        if (!controlsEnabled) enableControls();
    } else {
        el.className = 'status disconnected';
        el.textContent = '● Connection Lost';
        console.warn('🔴 Connection status: LOST — disabling controls');
        disableControls();
    }
}

function checkHeartbeat() {
    const elapsed = Date.now() - lastHeartbeat;
    if (elapsed > 4000) {
        console.warn(`⏰ Heartbeat timeout: ${elapsed}ms since last heartbeat (threshold: 4000ms)`);
        setConnected(false);
    }
}

// --- Controls Enable/Disable ---

function disableControls() {
    controlsEnabled = false;
    const buttons = document.querySelectorAll('.actuator-card button');
    buttons.forEach(b => b.disabled = true);
    console.log(`🔒 Controls DISABLED (${buttons.length} buttons)`);
}

async function enableControls() {
    console.log('🔓 Re-enabling controls — fetching fresh state first...');
    try {
        const res = await fetch(`${API}/status`);
        const data = await res.json();
        console.log('✅ Fresh state received:', data.actuators.actuators);
        renderActuators(data.actuators.actuators);
        controlsEnabled = true;
        document.querySelectorAll('.actuator-card button').forEach(b => b.disabled = false);
        console.log('🔓 Controls ENABLED');
    } catch (err) {
        console.error('❌ Failed to fetch status — controls remain disabled:', err);
    }
}

// --- Render Sensors ---

function renderSensors(sensors) {
    const container = document.getElementById('sensor-cards');
    if (!container.children.length) {
        console.log('🎨 Rendering sensor cards for first time:', Object.keys(sensors));
        container.innerHTML = Object.entries(sensors).map(([name, s]) => `
            <div class="card" id="sensor-${name}">
                <h3>${name.replace(/_/g, ' ')}</h3>
                <span class="value">${s.value}</span><span class="unit">${s.unit}</span>
                <div class="stale-badge">⚠️ STALE</div>
            </div>
        `).join('');
    } else {
        Object.entries(sensors).forEach(([name, s]) => {
            const card = document.getElementById(`sensor-${name}`);
            if (!card) return;
            card.querySelector('.value').textContent = s.value;
            card.classList.toggle('alarm', s.alarm);
            card.classList.remove('stale');
        });
    }
}

// --- Render Actuators ---

function renderActuators(actuators) {
    console.log('🎨 Rendering actuator cards:', Object.keys(actuators));
    const container = document.getElementById('actuator-cards');
    container.innerHTML = Object.entries(actuators).map(([name, a]) => `
        <div class="card actuator-card" id="actuator-${name}">
            <h3>${name.replace(/_/g, ' ')}</h3>
            <span class="state ${a.state}">${a.state.toUpperCase()}</span>
            ${a.speed_pct !== null && a.speed_pct !== undefined ? `<span class="unit">Speed: ${a.speed_pct}%</span>` : ''}
            ${a.intensity_pct !== null && a.intensity_pct !== undefined ? `<span class="unit">Intensity: ${a.intensity_pct}%</span>` : ''}
            <div class="actuator-actions">
                ${a.allowed_states.map(s => 
                    `<button onclick="confirmCommand('${name}', 'set_state', {state: '${s}'})" ${!controlsEnabled ? 'disabled' : ''}>${s.toUpperCase()}</button>`
                ).join(' ')}
            </div>
        </div>
    `).join('');
}

// --- Commands ---

let pendingCommand = null;

function confirmCommand(target, action, params) {
    pendingCommand = { unit_id: 'pbr-wiley-001', target, action, params };
    console.log('❓ Confirm command:', pendingCommand);
    document.getElementById('confirm-message').textContent =
        `Set ${target.replace(/_/g, ' ')} → ${action}: ${JSON.stringify(params)}`;
    document.getElementById('confirm-dialog').showModal();
}

document.getElementById('confirm-ok').addEventListener('click', async () => {
    document.getElementById('confirm-dialog').close();
    if (!pendingCommand) return;
    console.log('📤 Sending command:', pendingCommand);
    try {
        const res = await fetch(`${API}/commands`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(pendingCommand),
        });
        const ack = await res.json();
        if (res.ok) {
            console.log('✅ Command accepted:', ack);
            showToast(ack.message || 'Command accepted', 'success');
        } else {
            console.warn('⚠️ Command rejected:', ack);
            showToast(ack.detail?.message || 'Command rejected', 'error');
        }
    } catch (err) {
        console.error('❌ Command network error:', err);
        showToast('Network error — command not sent', 'error');
    }
    pendingCommand = null;
});

document.getElementById('confirm-cancel').addEventListener('click', () => {
    console.log('🚫 Command cancelled by operator');
    document.getElementById('confirm-dialog').close();
    pendingCommand = null;
});

// --- Toast Notifications ---

function showToast(message, type = 'success') {
    console.log(`🍞 Toast [${type}]:`, message);
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

// --- Init ---

async function init() {
    console.log('⚡ Starting SSE connection + heartbeat monitor...');
    connectSSE();
    heartbeatTimer = setInterval(checkHeartbeat, 2000);
    console.log('⏱️ Heartbeat checker running every 2s (timeout threshold: 4s)');

    // Load initial state
    console.log('📥 Fetching initial system state...');
    try {
        const res = await fetch(`${API}/status`);
        const data = await res.json();
        console.log('✅ Initial state loaded:', {
            device: data.device_status,
            sensors: Object.keys(data.sensors.sensors),
            actuators: Object.keys(data.actuators.actuators),
        });
        renderSensors(data.sensors.sensors);
        renderActuators(data.actuators.actuators);
    } catch (err) {
        console.error('❌ Failed to load initial state:', err);
        setConnected(false);
    }
}

init();
