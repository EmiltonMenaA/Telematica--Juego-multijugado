#!/usr/bin/env python3
"""
PERSONA 3: Cliente Atacante (Python)
Internet: Arquitectura y Protocolos 2026-1

Responsabilidades:
- Conectar a Servidor C (socket TCP)
- Autenticarse con token de Persona 2
- Explorar mapa para encontrar recursos
- Atacar recursos cuando los encuentra
- Interface gráfica simple (tkinter)

Protocolo:
- LOGIN <username>
- MOVE <x> <y>
- SCAN
- ATTACK <resource_id>
- EXIT
"""

import socket
import threading
import tkinter as tk
from tkinter import messagebox, simpledialog
import json
import requests
from datetime import datetime
import logging
from enum import Enum
import time
from typing import Callable, Optional

# ============================================================================
# CONFIGURACIÓN
# ============================================================================

SERVER_HOST = 'localhost'
SERVER_PORT = 9090

IDENTITY_SERVER = 'http://localhost:5000'

MAP_WIDTH = 100
MAP_HEIGHT = 100

# Recursos críticos
RESOURCES = {
    'R1': {'x': 20, 'y': 20},
    'R2': {'x': 80, 'y': 80}
}

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('attacker_client.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ============================================================================
# ENUMS Y ESTRUCTURAS
# ============================================================================

class GameState(Enum):
    """Estados del juego"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    AUTHENTICATING = "authenticating"
    IN_LOBBY = "in_lobby"
    IN_GAME = "in_game"
    GAME_OVER = "game_over"


class AttackerClient:
    """Cliente atacante para el juego multijugador"""
    
    def __init__(self, username, token):
        """
        Inicializar cliente
        
        Args:
            username: nombre de usuario
            token: token de sesión de Persona 2
        """
        self.username = username
        self.token = token
        self.socket = None
        self.state = GameState.DISCONNECTED
        
        # Posición del jugador
        self.position = {'x': 0, 'y': 0}
        
        # Estado del juego
        self.room_id = None
        self.role = None
        self.game_active = False
        
        # Recursos encontrados
        self.discovered_resources = {}
        
        # Callbacks para UI
        self.on_position_update: Optional[Callable[[int, int], None]] = None
        self.on_resource_found: Optional[Callable[[str, int, int], None]] = None
        self.on_attack_alert: Optional[Callable[[str], None]] = None
        self.on_game_over: Optional[Callable[[str], None]] = None
        self.on_message: Optional[Callable[[str], None]] = None
        
        logger.info(f"Cliente atacante inicializado: {username}")
    
    # ========================================================================
    # CONEXIÓN Y AUTENTICACIÓN
    # ========================================================================
    
    def connect(self):
        """Conectar al servidor de juego"""
        try:
            logger.info(f"Conectando a {SERVER_HOST}:{SERVER_PORT}...")
            self.state = GameState.CONNECTING
            
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((SERVER_HOST, SERVER_PORT))
            
            logger.info("✅ Conectado al servidor")
            self._log_message("Conectado al servidor")
            
            # Iniciar hilo de lectura
            threading.Thread(target=self._read_loop, daemon=True).start()
            
            return True
        
        except Exception as e:
            logger.error(f"Error conectando: {str(e)}")
            self._log_message(f"❌ Error de conexión: {str(e)}")
            self.state = GameState.DISCONNECTED
            return False
    
    def login(self):
        """Autenticarse en el servidor"""
        try:
            self.state = GameState.AUTHENTICATING
            
            # Validar token con Persona 2
            response = requests.get(
                f"{IDENTITY_SERVER}/user",
                params={
                    'username': self.username,
                    'token': self.token
                },
                timeout=5
            )
            
            if response.status_code != 200:
                raise Exception("Token inválido o expirado")
            
            user_data = response.json()
            self.role = user_data['role']
            
            if self.role != 'ATTACKER':
                raise Exception(f"Rol incorrecto: {self.role} (necesario: ATTACKER)")
            
            logger.info(f"✅ Validación exitosa. Rol: {self.role}")
            self._log_message(f"Validación exitosa. Rol: {self.role}")
            
            # Enviar LOGIN al servidor
            self._send_command(f"LOGIN {self.username}")
            
            return True
        
        except requests.exceptions.RequestException as e:
            logger.error(f"Error de conexión con identidad: {str(e)}")
            self._log_message(f"❌ Error de identidad: {str(e)}")
            return False
        
        except Exception as e:
            logger.error(f"Error en login: {str(e)}")
            self._log_message(f"❌ Error de login: {str(e)}")
            return False
    
    def join_room(self, room_id):
        """Unirse a una sala"""
        try:
            logger.info(f"Intentando unirse a sala {room_id}...")
            self._send_command(f"JOIN {room_id}")
            self.room_id = room_id
            logger.info(f"Comando JOIN enviado para sala {room_id}")
            self._log_message(f"Solicitud enviada para unirse a sala {room_id}")
            
            return True
        
        except Exception as e:
            logger.error(f"Error uniéndose a sala: {str(e)}")
            self._log_message(f"❌ Error: {str(e)}")
            return False
    
    # ========================================================================
    # COMANDOS DEL JUEGO
    # ========================================================================
    
    def move(self, x, y):
        """Mover a nueva posición"""
        try:
            # Validar límites del mapa
            if not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT):
                self._log_message(f"❌ Posición fuera del mapa: ({x}, {y})")
                return False
            
            logger.info(f"Moviendo a ({x}, {y})")
            self._send_command(f"MOVE {x} {y}")
            
            self.position = {'x': x, 'y': y}
            return True
        
        except Exception as e:
            logger.error(f"Error en movimiento: {str(e)}")
            return False
    
    def scan(self):
        """Escanear recursos cercanos"""
        try:
            logger.info("Escaneando recursos...")
            self._send_command("SCAN")
            return True
        
        except Exception as e:
            logger.error(f"Error en escaneo: {str(e)}")
            return False
    
    def attack(self, resource_id):
        """Atacar un recurso"""
        try:
            # Verificar que está cerca del recurso
            if resource_id not in RESOURCES:
                self._log_message(f"❌ Recurso desconocido: {resource_id}")
                return False
            
            resource = RESOURCES[resource_id]
            distance = self._calculate_distance(
                self.position['x'], self.position['y'],
                resource['x'], resource['y']
            )
            
            if distance > 5:
                self._log_message(f"❌ Muy lejos del recurso (distancia: {distance:.1f})")
                return False
            
            logger.info(f"Atacando {resource_id}...")
            self._send_command(f"ATTACK {resource_id}")
            
            self._log_message(f"⚔️ Atacando {resource_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error en ataque: {str(e)}")
            return False
    
    # ========================================================================
    # COMUNICACIÓN CON SERVIDOR
    # ========================================================================
    
    def _read_loop(self):
        """Loop de lectura de mensajes del servidor"""
        try:
            while self.socket:
                data = self.socket.recv(1024)
                
                if not data:
                    logger.warning("Servidor cerró conexión")
                    self._on_disconnected()
                    break
                
                message = data.decode().strip()
                if message:
                    self._process_message(message)
        
        except Exception as e:
            logger.error(f"Error en lectura: {str(e)}")
            self._on_disconnected()
    
    def _process_message(self, message):
        """Procesar mensaje del servidor"""
        try:
            logger.debug(f"Recibido: {message}")
            
            parts = message.split()
            if not parts:
                return
            
            command = parts[0]
            
            # Respuestas de OK
            if command == "OK":
                sub_cmd = parts[1] if len(parts) > 1 else ""
                self._log_message(f"✅ {sub_cmd} exitoso")
                if sub_cmd == "LOGIN":
                    self.state = GameState.IN_LOBBY
                elif sub_cmd == "JOIN":
                    self.state = GameState.IN_GAME
                    self.game_active = True
            
            # Error
            elif command == "ERROR":
                error = " ".join(parts[1:]) if len(parts) > 1 else "Unknown"
                self._log_message(f"❌ Error: {error}")
                logger.warning(f"Error del servidor: {error}")
            
            # Posición actualizada
            elif command == "POSITION":
                x, y = int(parts[1]), int(parts[2])
                self.position = {'x': x, 'y': y}
                self._log_message(f"📍 Posición: ({x}, {y})")
                if self.on_position_update:
                    self.on_position_update(x, y)
            
            # Recurso encontrado
            elif command == "RESOURCE_FOUND":
                resource_id = parts[1]
                x, y = int(parts[2]), int(parts[3])
                self.discovered_resources[resource_id] = {'x': x, 'y': y}
                self._log_message(f"🔍 ¡Recurso encontrado! {resource_id} en ({x}, {y})")
                logger.info(f"🔍 Recurso encontrado: {resource_id} en ({x}, {y})")
                if self.on_resource_found:
                    self.on_resource_found(resource_id, x, y)
            
            # Ataque iniciado
            elif command == "ATTACK_STARTED":
                resource_id = parts[1]
                self._log_message(f"⚔️ Ataque iniciado en {resource_id}")
            
            # Alerta de defensa
            elif command == "ATTACK_ALERT":
                resource_id = parts[1]
                self._log_message(f"🛡️ ALERTA: Defensor respondiendo a ataque en {resource_id}")
                if self.on_attack_alert:
                    self.on_attack_alert(resource_id)
            
            # Ataque exitoso
            elif command == "ATTACK_FAILED":
                resource_id = parts[1]
                self._log_message(f"❌ Ataque fallido en {resource_id} - Defensor llegó a tiempo")

            # Defensa exitosa (variante de protocolo)
            elif command == "DEFEND_SUCCESS":
                resource_id = parts[1]
                self._log_message(f"🛡️ Defensa exitosa en {resource_id}")

            # Defensa fallida
            elif command == "DEFEND_FAILED":
                resource_id = parts[1]
                self._log_message(f"⚠️ Defensa fallida en {resource_id}")
            
            # Fin del juego
            elif command == "GAME_OVER":
                resultado = " ".join(parts[1:]) if len(parts) > 1 else "UNKNOWN"
                self._on_game_over(resultado)
            
            else:
                logger.warning(f"Comando desconocido: {command}")
        
        except Exception as e:
            logger.error(f"Error procesando mensaje: {str(e)}")
    
    # ========================================================================
    # UTILIDADES
    # ========================================================================
    
    def _calculate_distance(self, x1, y1, x2, y2):
        """Calcular distancia euclidiana"""
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    
    def _send_command(self, command):
        """Enviar comando al servidor"""
        try:
            if not self.socket:
                raise Exception("No conectado al servidor")
            
            message = command + "\n"
            self.socket.sendall(message.encode())
            logger.debug(f"Enviado: {command}")
        
        except Exception as e:
            logger.error(f"Error enviando comando: {str(e)}")
    
    def _log_message(self, message):
        """Log de mensaje para UI"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        full_message = f"[{timestamp}] {message}"
        logger.info(full_message)
        if self.on_message:
            self.on_message(full_message)
    
    def _on_disconnected(self):
        """Callback cuando desconecta"""
        self.state = GameState.DISCONNECTED
        self._log_message("❌ Desconectado del servidor")
    
    def _on_game_over(self, resultado):
        """Callback cuando termina juego"""
        self.state = GameState.GAME_OVER
        self.game_active = False
        self._log_message(f"🏁 JUEGO TERMINADO: {resultado}")
        if self.on_game_over:
            self.on_game_over(resultado)
    
    def disconnect(self):
        """Desconectar del servidor"""
        try:
            if self.socket:
                self._send_command("EXIT")
                self.socket.close()
                self.socket = None
                logger.info("Desconectado")
        
        except Exception as e:
            logger.error(f"Error desconectando: {str(e)}")


# ============================================================================
# INTERFACE GRÁFICA
# ============================================================================

class AttackerUI:
    """Interface gráfica para cliente atacante"""
    
    def __init__(self, root):
        """Inicializar UI"""
        self.root = root
        self.root.title("🎮 Atacante - Juego Multijugador")
        self.root.geometry("800x600")
        
        self.client = None
        
        self._create_widgets()
        self._setup_styles()
    
    def _create_widgets(self):
        """Crear widgets"""
        
        # ===== PANEL DE CONEXIÓN =====
        connection_frame = tk.Frame(self.root, bg="white", relief=tk.FLAT)
        connection_frame.pack(fill=tk.X, padx=10, pady=10)
        
        tk.Label(connection_frame, text="CONECTAR", font=("Arial", 12, "bold"), bg="white").pack(anchor=tk.W)
        
        # Username
        tk.Label(connection_frame, text="Usuario:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        self.username_var = tk.StringVar(value="attacker1")
        tk.Entry(connection_frame, textvariable=self.username_var, width=30).pack(fill=tk.X)
        
        # Password
        tk.Label(connection_frame, text="Contraseña:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        self.password_var = tk.StringVar(value="pass123")
        tk.Entry(connection_frame, textvariable=self.password_var, width=30, show="*").pack(fill=tk.X)
        
        # Server info
        tk.Label(connection_frame, text="Servidor:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        tk.Label(connection_frame, text=f"C: {SERVER_HOST}:{SERVER_PORT} | Identidad: {IDENTITY_SERVER}", 
                bg="white", fg="gray").pack(anchor=tk.W)
        
        # Botones conexión
        btn_frame = tk.Frame(connection_frame, bg="white")
        btn_frame.pack(fill=tk.X, pady=10)
        
        tk.Button(btn_frame, text="Obtener Token", command=self._get_token, width=15, bg="#4CAF50", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Conectar", command=self._connect, width=15, bg="#2196F3", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="Desconectar", command=self._disconnect, width=15, bg="#f44336", fg="white").pack(side=tk.LEFT, padx=5)
        
        self.token_var = tk.StringVar(value="")
        tk.Label(connection_frame, text="Token:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        tk.Entry(connection_frame, textvariable=self.token_var, width=60, state=tk.DISABLED).pack(fill=tk.X)
        
        # ===== PANEL DE JUEGO =====
        game_frame = tk.Frame(self.root, bg="white", relief=tk.FLAT)
        game_frame.pack(fill=tk.X, padx=10, pady=10)
        
        tk.Label(game_frame, text="JUEGO", font=("Arial", 12, "bold"), bg="white").pack(anchor=tk.W)
        
        # Room ID
        tk.Label(game_frame, text="Room ID:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        self.room_var = tk.StringVar(value="1")
        tk.Entry(game_frame, textvariable=self.room_var, width=10).pack(anchor=tk.W)
        
        tk.Button(game_frame, text="Unirse a sala", command=self._join_room, bg="#FF9800", fg="white").pack(fill=tk.X, pady=10)
        
        # Movimiento
        tk.Label(game_frame, text="Movimiento:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        
        move_frame = tk.Frame(game_frame, bg="white")
        move_frame.pack(fill=tk.X, pady=5)
        
        tk.Label(move_frame, text="X:", bg="white").pack(side=tk.LEFT)
        self.move_x_var = tk.StringVar(value="50")
        tk.Entry(move_frame, textvariable=self.move_x_var, width=5).pack(side=tk.LEFT, padx=5)
        
        tk.Label(move_frame, text="Y:", bg="white").pack(side=tk.LEFT, padx=(20, 0))
        self.move_y_var = tk.StringVar(value="50")
        tk.Entry(move_frame, textvariable=self.move_y_var, width=5).pack(side=tk.LEFT, padx=5)
        
        tk.Button(move_frame, text="Mover", command=self._move, bg="#2196F3", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Button(move_frame, text="Escanear", command=self._scan, bg="#9C27B0", fg="white").pack(side=tk.LEFT, padx=5)
        
        # Ataque
        tk.Label(game_frame, text="Recurso a atacar:", bg="white").pack(anchor=tk.W, pady=(10, 0))
        
        attack_frame = tk.Frame(game_frame, bg="white")
        attack_frame.pack(fill=tk.X, pady=5)
        
        self.attack_var = tk.StringVar(value="R1")
        tk.OptionMenu(attack_frame, self.attack_var, "R1", "R2").pack(side=tk.LEFT)
        tk.Button(attack_frame, text="Atacar", command=self._attack, bg="#f44336", fg="white").pack(side=tk.LEFT, padx=5)
        
        # ===== PANEL DE LOGS =====
        log_frame = tk.Frame(self.root, bg="white", relief=tk.SUNKEN)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        tk.Label(log_frame, text="EVENTOS", font=("Arial", 12, "bold"), bg="white").pack(anchor=tk.W)
        
        scrollbar = tk.Scrollbar(log_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.log_text = tk.Text(log_frame, height=15, yscrollcommand=scrollbar.set, bg="#f5f5f5", fg="#333")
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        scrollbar.config(command=self.log_text.yview)
        
        self._log_ui("🎮 Interface iniciada")
    
    def _setup_styles(self):
        """Configurar estilos"""
        self.root.configure(bg="white")
    
    def _log_ui(self, message):
        """Log en UI"""
        def append_message():
            self.log_text.insert(tk.END, message + "\n")
            self.log_text.see(tk.END)

        # Los callbacks del socket vienen de otro hilo.
        if threading.current_thread() is threading.main_thread():
            append_message()
        else:
            self.root.after(0, append_message)
    
    def _get_token(self):
        """Obtener token de Persona 2"""
        try:
            username = self.username_var.get()
            password = self.password_var.get()
            
            if not username or not password:
                messagebox.showerror("Error", "Ingresa usuario y contraseña")
                return
            
            self._log_ui(f"Obteniendo token para {username}...")
            
            response = requests.post(
                f"{IDENTITY_SERVER}/login",
                json={"username": username, "password": password},
                timeout=5
            )
            
            if response.status_code == 200:
                data = response.json()
                self.token_var.set(data['token'])
                self._log_ui(f"✅ Token obtenido. Rol: {data['role']}")
            else:
                self._log_ui(f"❌ Error: {response.json().get('message')}")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _connect(self):
        """Conectar al servidor"""
        try:
            username = self.username_var.get()
            token = self.token_var.get()
            
            if not username or not token:
                messagebox.showerror("Error", "Obtén token primero")
                return
            
            self.client = AttackerClient(username, token)
            self.client.on_message = self._log_ui
            self.client.on_position_update = self._on_position_update
            self.client.on_resource_found = self._on_resource_found
            self.client.on_attack_alert = self._on_attack_alert
            self.client.on_game_over = self._on_game_over
            
            if self.client.connect() and self.client.login():
                self._log_ui("✅ Conectado y autenticado")
            else:
                self._log_ui("❌ Error de conexión")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _disconnect(self):
        """Desconectar"""
        try:
            if self.client:
                self.client.disconnect()
                self._log_ui("Desconectado")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _join_room(self):
        """Unirse a sala"""
        try:
            room_id = int(self.room_var.get())
            if self.client and self.client.join_room(room_id):
                self._log_ui(f"Unido a sala {room_id}")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _move(self):
        """Mover"""
        try:
            x = int(self.move_x_var.get())
            y = int(self.move_y_var.get())
            
            if self.client and self.client.move(x, y):
                self._log_ui(f"Moviendo a ({x}, {y})")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _scan(self):
        """Escanear"""
        try:
            if self.client and self.client.scan():
                self._log_ui("Escaneando recursos...")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _attack(self):
        """Atacar"""
        try:
            resource = self.attack_var.get()
            if self.client and self.client.attack(resource):
                self._log_ui(f"Atacando {resource}...")
        
        except Exception as e:
            self._log_ui(f"❌ Error: {str(e)}")
    
    def _on_position_update(self, x, y):
        """Callback: posición actualizada"""
        self._log_ui(f"📍 Tu posición: ({x}, {y})")
    
    def _on_resource_found(self, resource_id, x, y):
        """Callback: recurso encontrado"""
        self._log_ui(f"🔍 ¡RECURSO ENCONTRADO! {resource_id} en ({x}, {y})")

    def _on_attack_alert(self, resource_id):
        """Callback: alerta de ataque"""
        self._log_ui(f"🛡️ ALERTA DE ATAQUE en {resource_id}")
    
    def _on_game_over(self, resultado):
        """Callback: juego terminado"""
        self._log_ui(f"🏁 JUEGO TERMINADO: {resultado}")
        messagebox.showinfo("Juego Terminado", f"Resultado: {resultado}")


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    logger.info("═" * 80)
    logger.info("INICIANDO CLIENTE ATACANTE")
    logger.info("═" * 80)
    
    root = tk.Tk()
    ui = AttackerUI(root)
    
    root.mainloop()
