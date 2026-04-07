const resources = {
    R1: { x: 20, y: 20 },
    R2: { x: 80, y: 80 }
};

const state = {
    token: localStorage.getItem('token') || '',
    username: localStorage.getItem('username') || '',
    role: localStorage.getItem('role') || '',
    roomId: localStorage.getItem('roomId') || '',
    position: { x: 50, y: 50 },
    discovered: new Set()
};

function showMessage(id, text, type) {
    const el = document.getElementById(id);
    if (!el) return;
    el.className = 'message ' + type;
    el.textContent = text;
}

function saveSession(data) {
    state.token = data.token;
    state.username = data.username;
    state.role = data.role;

    localStorage.setItem('token', state.token);
    localStorage.setItem('username', state.username);
    localStorage.setItem('role', state.role);
}

function getSelectedRole() {
    const selected = document.querySelector('input[name="role"]:checked');
    return selected ? selected.value : 'ATTACKER';
}

async function doLogin() {
    const username = document.getElementById('loginUsername').value.trim();
    const password = document.getElementById('loginPassword').value;

    if (!username || !password) {
        showMessage('loginMessage', 'Completa usuario y contrasena', 'error');
        return;
    }

    try {
        const response = await fetch('/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        const data = await response.json();

        if (data.status === 'ok') {
            saveSession(data);
            window.location.href = '/salas';
        } else {
            showMessage('loginMessage', data.message || 'Error de login', 'error');
        }
    } catch (err) {
        showMessage('loginMessage', err.message, 'error');
    }
}

async function doRegister() {
    const username = document.getElementById('registerUsername').value.trim();
    const password = document.getElementById('registerPassword').value;
    const role = getSelectedRole();

    if (!username || !password) {
        showMessage('registerMessage', 'Completa usuario y contrasena', 'error');
        return;
    }

    try {
        const response = await fetch('/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password, role })
        });
        const data = await response.json();

        if (data.status === 'ok') {
            saveSession(data);
            window.location.href = '/salas';
        } else {
            showMessage('registerMessage', data.message || 'Error de registro', 'error');
        }
    } catch (err) {
        showMessage('registerMessage', err.message, 'error');
    }
}

async function loadRooms() {
    const roomsList = document.getElementById('roomsList');
    if (!roomsList) return;

    if (!state.token || !state.username) {
        window.location.href = '/login';
        return;
    }

    try {
        const response = await fetch('/rooms');
        const rooms = await response.json();

        if (!Array.isArray(rooms) || rooms.length === 0) {
            roomsList.innerHTML = '<div class="panel">No hay salas activas.</div>';
            return;
        }

        roomsList.innerHTML = rooms.map(room => `
            <div class="room-card">
                <h4>Sala #${room.room_id}</h4>
                <p>Estado: ${room.status}</p>
                <p>Jugadores: ${room.players}</p>
                <button class="btn btn-primary" data-room="${room.room_id}">Entrar</button>
            </div>
        `).join('');

        roomsList.querySelectorAll('button[data-room]').forEach(btn => {
            btn.addEventListener('click', () => joinRoom(parseInt(btn.dataset.room, 10)));
        });
    } catch (err) {
        showMessage('roomsMessage', err.message, 'error');
    }
}

async function joinRoom(roomId) {
    try {
        const response = await fetch('/join', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                username: state.username,
                token: state.token,
                room_id: roomId
            })
        });
        const data = await response.json();

        if (data.status === 'ok') {
            state.roomId = String(roomId);
            localStorage.setItem('roomId', state.roomId);
            window.location.href = '/juego';
        } else {
            showMessage('roomsMessage', data.message || 'No se pudo unir', 'error');
        }
    } catch (err) {
        showMessage('roomsMessage', err.message, 'error');
    }
}

function addEvent(text) {
    const list = document.getElementById('eventList');
    if (!list) return;
    const li = document.createElement('li');
    li.textContent = text;
    list.prepend(li);
}

function calcDistance(a, b) {
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    return Math.sqrt(dx * dx + dy * dy);
}

function renderMap() {
    const map = document.getElementById('gameMap');
    const badge = document.getElementById('positionBadge');
    if (!map || !badge) return;

    map.innerHTML = '';

    Object.entries(resources).forEach(([id, r]) => {
        const marker = document.createElement('div');
        marker.className = `marker ${id.toLowerCase()}`;
        marker.style.left = `${r.x}%`;
        marker.style.top = `${100 - r.y}%`;
        map.appendChild(marker);
    });

    const player = document.createElement('div');
    player.className = 'marker player';
    player.style.left = `${state.position.x}%`;
    player.style.top = `${100 - state.position.y}%`;
    map.appendChild(player);

    badge.textContent = `Posicion: (${state.position.x},${state.position.y})`;
}

function detectResourcesIfAttacker() {
    if (state.role !== 'ATTACKER') return;

    Object.entries(resources).forEach(([id, r]) => {
        const d = calcDistance(state.position, r);
        if (d <= 5 && !state.discovered.has(id)) {
            state.discovered.add(id);
            addEvent(`RESOURCE_FOUND ${id} ${r.x} ${r.y}`);
            showMessage('gameMessage', `Detectaste ${id} automaticamente (distancia ${d.toFixed(1)})`, 'success');

            const attackResource = document.getElementById('attackResource');
            if (attackResource) {
                attackResource.value = id;
            }

            const defendResource = document.getElementById('defendResource');
            if (defendResource) {
                defendResource.value = id;
            }
        }
    });
}

function setupGamePage() {
    if (!document.getElementById('gameMap')) return;

    if (!state.token || !state.username) {
        window.location.href = '/login';
        return;
    }

    const isAttacker = state.role === 'ATTACKER';
    const attackerPanel = document.getElementById('attackerPanel');
    const defenderPanel = document.getElementById('defenderPanel');
    if (attackerPanel && defenderPanel) {
        attackerPanel.classList.toggle('hidden', !isAttacker);
        defenderPanel.classList.toggle('hidden', isAttacker);
    }

    document.getElementById('moveBtn').addEventListener('click', () => {
        const x = parseInt(document.getElementById('moveX').value, 10);
        const y = parseInt(document.getElementById('moveY').value, 10);
        if (Number.isNaN(x) || Number.isNaN(y) || x < 0 || x > 99 || y < 0 || y > 99) {
            showMessage('gameMessage', 'MOVE invalido. Usa coordenadas 0..99', 'error');
            return;
        }
        state.position = { x, y };
        renderMap();
        addEvent(`MOVE ${x} ${y}`);
        detectResourcesIfAttacker();
    });

    const scanBtn = document.getElementById('scanBtn');
    if (scanBtn) {
        scanBtn.addEventListener('click', () => {
            if (state.role !== 'ATTACKER') {
                showMessage('gameMessage', 'Solo ATTACKER puede usar SCAN', 'error');
                return;
            }
            addEvent('SCAN');
            detectResourcesIfAttacker();
        });
    }

    const attackBtn = document.getElementById('attackBtn');
    if (attackBtn) {
        attackBtn.addEventListener('click', () => {
            const resourceId = document.getElementById('attackResource').value;
            const target = resources[resourceId];
            const d = calcDistance(state.position, target);

            if (state.role !== 'ATTACKER') {
                showMessage('gameMessage', 'Solo ATTACKER puede atacar', 'error');
                return;
            }
            if (d > 5) {
                showMessage('gameMessage', `No puedes ATTACK ${resourceId}. Distancia ${d.toFixed(1)} (> 5)`, 'error');
                return;
            }

            addEvent(`ATTACK ${resourceId}`);
            addEvent(`ATTACK_STARTED ${resourceId}`);
            addEvent(`ATTACK_ALERT ${resourceId}`);
            showMessage('gameMessage', `Ataque iniciado en ${resourceId}`, 'success');
        });
    }

    const defendBtn = document.getElementById('defendBtn');
    if (defendBtn) {
        defendBtn.addEventListener('click', () => {
            const resourceId = document.getElementById('defendResource').value;
            const target = resources[resourceId];
            const d = calcDistance(state.position, target);

            if (state.role !== 'DEFENDER') {
                showMessage('gameMessage', 'Solo DEFENDER puede defender', 'error');
                return;
            }
            if (d > 5) {
                addEvent(`DEFEND_FAILED ${resourceId}`);
                showMessage('gameMessage', `DEFEND_FAILED ${resourceId}`, 'error');
                return;
            }

            addEvent(`DEFEND_SUCCESS ${resourceId}`);
            showMessage('gameMessage', `DEFEND_SUCCESS ${resourceId}`, 'success');
        });
    }

    renderMap();
}

function setupLoginPage() {
    const loginBtn = document.getElementById('loginBtn');
    const registerBtn = document.getElementById('registerBtn');
    if (!loginBtn || !registerBtn) return;

    loginBtn.addEventListener('click', doLogin);
    registerBtn.addEventListener('click', doRegister);
}

function setupRoomsPage() {
    const reloadBtn = document.getElementById('reloadRoomsBtn');
    if (!reloadBtn) return;

    reloadBtn.addEventListener('click', loadRooms);
    loadRooms();
}

setupLoginPage();
setupRoomsPage();
setupGamePage();
