const resources = {
    R1: { x: 20, y: 20 },
    R2: { x: 80, y: 80 }
};

const state = {
    token: localStorage.getItem('token') || '',
    username: localStorage.getItem('username') || '',
    role: localStorage.getItem('role') || '',
    roomId: null,
    position: { x: 50, y: 50 },
    discovered: new Set()
};

const navWelcome = document.getElementById('navWelcome');
const navLogin = document.getElementById('navLogin');
const navRegister = document.getElementById('navRegister');
const navRooms = document.getElementById('navRooms');
const navGame = document.getElementById('navGame');
const viewWelcome = document.getElementById('viewWelcome');
const viewLogin = document.getElementById('viewLogin');
const viewRegister = document.getElementById('viewRegister');
const viewRooms = document.getElementById('viewRooms');
const viewGame = document.getElementById('viewGame');
const startBtn = document.getElementById('startBtn');

const sessionUser = document.getElementById('sessionUser');
const sessionRole = document.getElementById('sessionRole');
const sessionRoom = document.getElementById('sessionRoom');

const loginBtn = document.getElementById('loginBtn');
const registerBtn = document.getElementById('registerBtn');
const logoutBtn = document.getElementById('logoutBtn');
const reloadRoomsBtn = document.getElementById('reloadRoomsBtn');

const moveBtn = document.getElementById('moveBtn');
const scanBtn = document.getElementById('scanBtn');
const attackBtn = document.getElementById('attackBtn');
const defendBtn = document.getElementById('defendBtn');

function showView(id) {
    [viewWelcome, viewLogin, viewRegister, viewRooms, viewGame].forEach(v => v.classList.remove('active'));
    [navWelcome, navLogin, navRegister, navRooms, navGame].forEach(v => v.classList.remove('active'));

    if (id === 'welcome') {
        viewWelcome.classList.add('active');
        navWelcome.classList.add('active');
    }

    if (id === 'login') {
        viewLogin.classList.add('active');
        navLogin.classList.add('active');
    }
    if (id === 'register') {
        viewRegister.classList.add('active');
        navRegister.classList.add('active');
    }
    if (id === 'rooms') {
        viewRooms.classList.add('active');
        navRooms.classList.add('active');
    }
    if (id === 'game') {
        viewGame.classList.add('active');
        navGame.classList.add('active');
    }
}

function showMessage(id, text, type) {
    const el = document.getElementById(id);
    el.className = 'message ' + type;
    el.textContent = text;
}

function clearMessage(id) {
    const el = document.getElementById(id);
    el.className = 'message';
    el.textContent = '';
}

function saveSession(data) {
    state.token = data.token;
    state.username = data.username;
    state.role = data.role;

    localStorage.setItem('token', state.token);
    localStorage.setItem('username', state.username);
    localStorage.setItem('role', state.role);

    updateSessionUi();
}

function logout() {
    state.token = '';
    state.username = '';
    state.role = '';
    state.roomId = null;
    state.discovered.clear();

    localStorage.removeItem('token');
    localStorage.removeItem('username');
    localStorage.removeItem('role');

    navGame.disabled = true;
    updateSessionUi();
    showView('login');
}

function updateSessionUi() {
    sessionUser.textContent = state.username || '-';
    sessionRole.textContent = state.role || '-';
    sessionRoom.textContent = state.roomId || '-';

    const isAttacker = state.role === 'ATTACKER';
    document.getElementById('attackerPanel').classList.toggle('hidden', !isAttacker);
    document.getElementById('defenderPanel').classList.toggle('hidden', isAttacker);
}

function getRoleFromRadio() {
    const selected = document.querySelector('input[name="role"]:checked');
    return selected ? selected.value : 'ATTACKER';
}

async function doLogin() {
    clearMessage('loginMessage');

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
            showMessage('loginMessage', `Bienvenido ${data.username} (${data.role})`, 'success');
            showView('rooms');
            await loadRooms();
        } else {
            showMessage('loginMessage', data.message || 'Error de login', 'error');
        }
    } catch (err) {
        showMessage('loginMessage', err.message, 'error');
    }
}

async function doRegister() {
    clearMessage('registerMessage');

    const username = document.getElementById('registerUsername').value.trim();
    const password = document.getElementById('registerPassword').value;
    const role = getRoleFromRadio();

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
            showMessage('registerMessage', `Cuenta creada con rol ${data.role}`, 'success');
            showView('rooms');
            await loadRooms();
        } else {
            showMessage('registerMessage', data.message || 'Error de registro', 'error');
        }
    } catch (err) {
        showMessage('registerMessage', err.message, 'error');
    }
}

async function loadRooms() {
    clearMessage('roomsMessage');

    if (!state.token) {
        showMessage('roomsMessage', 'Debes iniciar sesion', 'error');
        return;
    }

    const roomsList = document.getElementById('roomsList');

    try {
        const response = await fetch('/rooms');
        const rooms = await response.json();

        if (!Array.isArray(rooms) || rooms.length === 0) {
            roomsList.innerHTML = '<div class="room-card"><h4>Sin salas</h4><p>No hay salas activas por ahora.</p></div>';
            return;
        }

        roomsList.innerHTML = rooms.map(r => `
            <div class="room-card">
                <h4>Sala #${r.room_id}</h4>
                <p>Estado: ${r.status}</p>
                <p>Jugadores: ${r.players}</p>
                <button class="primary-btn" data-room="${r.room_id}">Entrar</button>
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
    clearMessage('roomsMessage');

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
            state.roomId = roomId;
            navGame.disabled = false;
            updateSessionUi();
            addEvent(`Entraste a sala ${roomId}`);
            renderMap();
            showView('game');
        } else {
            showMessage('roomsMessage', data.message || 'No se pudo unir a la sala', 'error');
        }
    } catch (err) {
        showMessage('roomsMessage', err.message, 'error');
    }
}

function addEvent(text) {
    const list = document.getElementById('eventList');
    const li = document.createElement('li');
    li.textContent = text;
    list.prepend(li);
}

function renderMap() {
    const map = document.getElementById('gameMap');
    map.innerHTML = '';

    Object.entries(resources).forEach(([id, r]) => {
        const marker = document.createElement('div');
        marker.className = `marker ${id.toLowerCase()}`;
        marker.style.left = `${r.x}%`;
        marker.style.top = `${100 - r.y}%`;
        marker.title = `${id} (${r.x},${r.y})`;
        map.appendChild(marker);
    });

    const player = document.createElement('div');
    player.className = 'marker player';
    player.style.left = `${state.position.x}%`;
    player.style.top = `${100 - state.position.y}%`;
    player.title = `Jugador (${state.position.x},${state.position.y})`;
    map.appendChild(player);

    document.getElementById('positionBadge').textContent = `Posicion: (${state.position.x},${state.position.y})`;
}

function calcDistance(a, b) {
    const dx = a.x - b.x;
    const dy = a.y - b.y;
    return Math.sqrt(dx * dx + dy * dy);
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

function doMove() {
    clearMessage('gameMessage');

    const x = parseInt(document.getElementById('moveX').value, 10);
    const y = parseInt(document.getElementById('moveY').value, 10);

    if (Number.isNaN(x) || Number.isNaN(y) || x < 0 || x > 99 || y < 0 || y > 99) {
        showMessage('gameMessage', 'MOVE invalido. Usa coordenadas dentro del mapa (0-99)', 'error');
        return;
    }

    state.position = { x, y };
    renderMap();
    addEvent(`MOVE ${x} ${y}`);
    detectResourcesIfAttacker();
}

function doScan() {
    if (state.role !== 'ATTACKER') {
        showMessage('gameMessage', 'Solo ATTACKER puede usar SCAN', 'error');
        return;
    }

    clearMessage('gameMessage');
    addEvent('SCAN');
    detectResourcesIfAttacker();
}

function doAttack() {
    if (state.role !== 'ATTACKER') {
        showMessage('gameMessage', 'Solo ATTACKER puede atacar', 'error');
        return;
    }

    clearMessage('gameMessage');

    const resourceId = document.getElementById('attackResource').value;
    const target = resources[resourceId];
    const d = calcDistance(state.position, target);

    if (d > 5) {
        showMessage('gameMessage', `No puedes ATTACK ${resourceId}. Distancia ${d.toFixed(1)} (> 5)`, 'error');
        return;
    }

    addEvent(`ATTACK ${resourceId}`);
    addEvent(`ATTACK_STARTED ${resourceId}`);
    addEvent(`ATTACK_ALERT ${resourceId}`);
    showMessage('gameMessage', `Ataque iniciado sobre ${resourceId}`, 'success');
}

function doDefend() {
    if (state.role !== 'DEFENDER') {
        showMessage('gameMessage', 'Solo DEFENDER puede defender', 'error');
        return;
    }

    clearMessage('gameMessage');

    const resourceId = document.getElementById('defendResource').value;
    const target = resources[resourceId];
    const d = calcDistance(state.position, target);

    if (d > 5) {
        addEvent(`DEFEND_FAILED ${resourceId}`);
        showMessage('gameMessage', `DEFEND_FAILED ${resourceId}. Debes acercarte al recurso`, 'error');
        return;
    }

    addEvent(`DEFEND_SUCCESS ${resourceId}`);
    showMessage('gameMessage', `DEFEND_SUCCESS ${resourceId}`, 'success');
}

navLogin.addEventListener('click', () => showView('login'));
navRegister.addEventListener('click', () => showView('register'));
navWelcome.addEventListener('click', () => showView('welcome'));
navRooms.addEventListener('click', async () => {
    showView('rooms');
    await loadRooms();
});
navGame.addEventListener('click', () => showView('game'));
startBtn.addEventListener('click', () => showView('login'));

loginBtn.addEventListener('click', doLogin);
registerBtn.addEventListener('click', doRegister);
logoutBtn.addEventListener('click', logout);
reloadRoomsBtn.addEventListener('click', loadRooms);

moveBtn.addEventListener('click', doMove);
scanBtn.addEventListener('click', doScan);
attackBtn.addEventListener('click', doAttack);
defendBtn.addEventListener('click', doDefend);

updateSessionUi();
renderMap();

if (state.token && state.username) {
    showView('rooms');
    loadRooms();
} else {
    showView('welcome');
}
