#!/usr/bin/env python3
"""
PERSONA 2: Servidor de Identidad + HTTP
Internet: Arquitectura y Protocolos 2026-1

Responsabilidades:
- Autenticación de usuarios
- Gestión de sesiones (tokens)
- Asignación de roles (ATTACKER/DEFENDER)
- Interface web para login + listar partidas
- API REST para que Servidor C valide usuarios

Puerto: 5000 (configurable)
"""

from flask import Flask, jsonify, request, render_template, g
import json
import sqlite3
from datetime import datetime, timedelta
import uuid
import os
import logging
from functools import wraps
import hashlib

# ============================================================================
# CONFIGURACIÓN
# ============================================================================

app = Flask(__name__)
app.secret_key = 'super-secret-key-change-in-production'

LOG_FILE = 'identity_server.log'
DB_FILE = 'identity.db'
PORT = int(os.getenv('IDENTITY_PORT', 5000))

# Configurar logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# BASE DE DATOS - USUARIO Y SESIONES
# ============================================================================

def init_db():
    """Inicializar base de datos y datos mínimos de arranque"""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Tabla de usuarios
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('ATTACKER', 'DEFENDER')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Tabla de sesiones/tokens
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            token TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    # Tabla de salas de juego
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER UNIQUE NOT NULL,
            status TEXT DEFAULT 'waiting' CHECK(status IN ('waiting', 'active', 'finished')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            max_players INTEGER DEFAULT 10
        )
    ''')
    
    # Tabla de jugadores en salas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS room_players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(room_id) REFERENCES rooms(id),
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    # Salas base para la interfaz web
    cursor.execute(
        'INSERT OR IGNORE INTO rooms (room_id, status) VALUES (?, ?)',
        (1, 'active')
    )
    cursor.execute(
        'INSERT OR IGNORE INTO rooms (room_id, status) VALUES (?, ?)',
        (2, 'waiting')
    )

    conn.commit()
    logger.info("Base de datos inicializada")
    conn.close()


def hash_password(password):
    """Hash de contraseña"""
    return hashlib.sha256(password.encode()).hexdigest()


def normalize_username(username):
    """Normalizar nombre de usuario para evitar errores por espacios."""
    return (username or '').strip()


def create_user(username, password, role):
    """Crear un usuario nuevo con rol ATTACKER o DEFENDER"""
    username = normalize_username(username)
    role = role.upper()
    if role not in ('ATTACKER', 'DEFENDER'):
        return None, 'Rol inválido'

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    try:
        cursor.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
            (username, hash_password(password), role)
        )
        conn.commit()
        return get_user(username), None
    except sqlite3.IntegrityError:
        return None, 'Usuario ya existe'
    finally:
        conn.close()


def get_user(username):
    """Obtener usuario de la BD"""
    username = normalize_username(username)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()
    
    return dict(user) if user else None


def create_session(user_id):
    """Crear una nueva sesión/token"""
    token = str(uuid.uuid4())
    expires_at = datetime.now() + timedelta(hours=24)
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO sessions (user_id, token, expires_at)
        VALUES (?, ?, ?)
    ''', (user_id, token, expires_at))
    
    conn.commit()
    conn.close()
    
    logger.info(f"Sesión creada para user_id={user_id}, token={token[:20]}...")
    
    return token


def build_auth_response(user, token):
    """Construir una respuesta estándar de autenticación"""
    return {
        'status': 'ok',
        'token': token,
        'role': user['role'],
        'id': user['id'],
        'username': user['username']
    }


def validate_token(token):
    """Validar que un token sea válido y no esté expirado"""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT s.user_id, u.username, u.role, s.expires_at
        FROM sessions s
        JOIN users u ON s.user_id = u.id
        WHERE s.token = ?
    ''', (token,))
    
    session = cursor.fetchone()
    conn.close()
    
    if not session:
        return None
    
    session_dict = dict(session)
    
    # Verificar que no esté expirado
    expires = datetime.fromisoformat(session_dict['expires_at'])
    if datetime.now() > expires:
        return None
    
    return session_dict


def require_auth(f):
    """Decorador para proteger endpoints que requieren autenticación"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.args.get('token') or request.json.get('token') if request.json else None
        
        if not token:
            logger.warning("Intento de acceso sin token")
            return jsonify({'error': 'Token requerido'}), 401
        
        session = validate_token(token)
        if not session:
            logger.warning(f"Token inválido o expirado: {token[:20]}...")
            return jsonify({'error': 'Token inválido o expirado'}), 401
        
        g.session = session
        return f(*args, **kwargs)
    
    return decorated


# ============================================================================
# ENDPOINTS HTTP
# ============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """
    POST /login
    
    Body: {"username": "attacker1", "password": "pass123"}
    
    Response: {
        "status": "ok",
        "token": "uuid-token",
        "role": "ATTACKER",
        "id": 1
    }
    """
    if request.method == 'GET':
        logger.info(f"GET /login - IP: {request.remote_addr}")
        return render_template('login.html')

    logger.info(f"POST /login - IP: {request.remote_addr}")
    
    try:
        data = request.get_json(silent=True) or {}
        username = normalize_username(data.get('username'))
        password = data.get('password') or ''
        
        if not username or not password:
            logger.warning(f"Login fallido: falta username o password")
            return jsonify({
                'status': 'error',
                'message': 'Username y password requeridos'
            }), 400
        
        user = get_user(username)
        
        if not user or user['password_hash'] != hash_password(password):
            logger.warning(f"Login fallido para usuario: {username}")
            return jsonify({
                'status': 'error',
                'message': 'Usuario o contraseña inválidos'
            }), 401
        
        token = create_session(user['id'])
        
        logger.info(f"Login exitoso: {username} (role: {user['role']})")
        
        return jsonify(build_auth_response(user, token)), 200
    
    except Exception as e:
        logger.error(f"Error en /login: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/register', methods=['POST'])
def register():
    """
    POST /register

    Body: {"username": "nuevo", "password": "1234", "role": "ATTACKER"}
    """
    logger.info(f"POST /register - IP: {request.remote_addr}")

    try:
        data = request.get_json(silent=True) or {}
        username = normalize_username(data.get('username'))
        password = data.get('password') or ''
        role = (data.get('role') or '').strip().upper()

        if not username or not password or not role:
            return jsonify({
                'status': 'error',
                'message': 'Username, password y role son requeridos'
            }), 400

        user, error_message = create_user(username, password, role)
        if not user:
            status_code = 409 if error_message == 'Usuario ya existe' else 400
            return jsonify({'status': 'error', 'message': error_message}), status_code

        token = create_session(user['id'])
        logger.info(f"Registro exitoso: {username} (role: {user['role']})")

        return jsonify(build_auth_response(user, token)), 201

    except Exception as e:
        logger.error(f"Error en /register: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/user', methods=['GET'])
def get_user_info():
    """
    GET /user?username=attacker1&token=uuid-token
    
    Usado por Servidor C para validar usuario y obtener rol
    
    Response: {
        "id": 1,
        "username": "attacker1",
        "role": "ATTACKER"
    }
    """
    logger.info(f"GET /user - IP: {request.remote_addr}")
    
    try:
        username = normalize_username(request.args.get('username'))
        token = request.args.get('token')
        
        if not username or not token:
            return jsonify({'error': 'username y token requeridos'}), 400
        
        session = validate_token(token)
        if not session:
            logger.warning(f"Token inválido para usuario {username}")
            return jsonify({'error': 'Token inválido'}), 401
        
        user = get_user(username)
        if not user:
            return jsonify({'error': 'Usuario no encontrado'}), 404

        if session['username'] != user['username']:
            logger.warning(f"Token no corresponde al usuario consultado: {username}")
            return jsonify({'error': 'Token inválido'}), 401
        
        response = {
            'id': user['id'],
            'username': user['username'],
            'role': user['role']
        }
        
        logger.info(f"User info retornada: {username}")
        
        return jsonify(response), 200
    
    except Exception as e:
        logger.error(f"Error en /user: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/validate', methods=['GET'])
def validate_user():
    """
    GET /validate?username=attacker1&token=uuid-token
    
    Endpoint simple para que C valide tokens
    
    Response: {"valid": true, "role": "ATTACKER"}
    """
    logger.info(f"GET /validate - IP: {request.remote_addr}")
    
    try:
        username = normalize_username(request.args.get('username'))
        token = request.args.get('token')
        
        if not username or not token:
            return jsonify({'valid': False, 'message': 'Parámetros faltantes'}), 400
        
        session = validate_token(token)
        
        if session and session['username'] == username:
            response = {
                'valid': True,
                'role': session['role'],
                'id': session['user_id']
            }
            logger.info(f"Validación exitosa: {username}")
            return jsonify(response), 200
        else:
            logger.warning(f"Validación fallida: {username}")
            return jsonify({'valid': False, 'role': None}), 401
    
    except Exception as e:
        logger.error(f"Error en /validate: {str(e)}")
        return jsonify({'valid': False, 'error': str(e)}), 500


@app.route('/rooms', methods=['GET'])
def list_rooms():
    """
    GET /rooms
    
    Listar todas las salas activas
    
    Response: [
        {"room_id": 1, "status": "active", "players": 2},
        ...
    ]
    """
    logger.info(f"GET /rooms - IP: {request.remote_addr}")
    
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT r.id, r.room_id, r.status,
                   COUNT(rp.user_id) as players
            FROM rooms r
            LEFT JOIN room_players rp ON r.id = rp.room_id
            WHERE r.status = 'active'
            GROUP BY r.id
            ORDER BY r.created_at DESC
        ''')
        
        rooms = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        logger.info(f"Rooms listadas: {len(rooms)} salas")
        
        return jsonify(rooms), 200
    
    except Exception as e:
        logger.error(f"Error en /rooms: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/join', methods=['POST'])
def join_room():
    """
    POST /join
    
    Body: {
        "username": "attacker1",
        "token": "uuid-token",
        "room_id": 1
    }
    
    Response: {
        "status": "ok",
        "room_id": 1,
        "message": "Te uniste a la sala 1"
    }
    """
    logger.info(f"POST /join - IP: {request.remote_addr}")
    
    try:
        data = request.get_json()
        username = normalize_username(data.get('username'))
        token = data.get('token')
        room_id = data.get('room_id')
        
        if not all([username, token, room_id]):
            return jsonify({'status': 'error', 'message': 'Parámetros incompletos'}), 400
        
        session = validate_token(token)
        if not session or session['username'] != username:
            return jsonify({'status': 'error', 'message': 'Token inválido'}), 401
        
        user = get_user(username)
        if not user:
            return jsonify({'status': 'error', 'message': 'Usuario no encontrado'}), 404
        
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Verificar que la sala existe
        cursor.execute('SELECT id FROM rooms WHERE room_id = ?', (room_id,))
        room = cursor.fetchone()
        
        if not room:
            conn.close()
            return jsonify({'status': 'error', 'message': 'Sala no encontrada'}), 404
        
        # Agregar jugador a la sala
        try:
            cursor.execute('''
                INSERT INTO room_players (room_id, user_id)
                VALUES (?, ?)
            ''', (room[0], user['id']))
            conn.commit()
            
            logger.info(f"Usuario {username} se unió a sala {room_id}")
            
            return jsonify({
                'status': 'ok',
                'room_id': room_id,
                'message': f'Te uniste a la sala {room_id}'
            }), 200
        
        except sqlite3.IntegrityError:
            logger.warning(f"Usuario {username} ya está en sala {room_id}")
            return jsonify({
                'status': 'error',
                'message': 'Ya estás en esta sala'
            }), 400
        finally:
            conn.close()
    
    except Exception as e:
        logger.error(f"Error en /join: {str(e)}")
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/', methods=['GET'])
def index():
    """
    Página home
    """
    logger.info(f"GET / - IP: {request.remote_addr}")
    return render_template('home.html')


@app.route('/salas', methods=['GET'])
def salas_page():
    """Página de salas"""
    logger.info(f"GET /salas - IP: {request.remote_addr}")
    return render_template('salas.html')


@app.route('/juego', methods=['GET'])
def juego_page():
    """Página de juego"""
    logger.info(f"GET /juego - IP: {request.remote_addr}")
    return render_template('juego.html')


@app.route('/health', methods=['GET'])
def health():
    """Health check para verificar que el servidor está vivo"""
    logger.info(f"GET /health - IP: {request.remote_addr}")
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200


