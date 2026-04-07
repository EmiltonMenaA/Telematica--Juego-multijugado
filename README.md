# Estado del proyecto

Este repo cubre la **Persona 2** y deja lista la base de la **Persona 3**.

## Qué ya está hecho

### Persona 2 - Servidor de identidad
- Login y registro funcionando.
- Tokens y sesiones.
- Roles de usuario.
- `/user`, `/validate`, `/rooms` y `/join` activos.
- Solo se muestran salas activas.
- Front separado por páginas: Home, Login, Salas y Juego.
- Interfaz responsive y más limpia para presentar.

### Persona 3 - Cliente atacante
- Cliente con GUI funcional.
- Login por HTTP contra Persona 2.
- Conexión por socket al juego.
- Comandos base: `MOVE`, `SCAN`, `ATTACK`.
- Manejo de mensajes y alertas del juego.

## Qué falta ahora mismo

- Levantar y conectar la **Persona 1** con el servidor real del juego.
- Hacer que el juego multijugador real quede activo en `9090`.
- Conectar el flujo completo entre identidad, atacante y defensor.
- Validar que `ATTACK`, `DEFEND`, `JOIN` y `MOVE` respondan de forma real entre personas.

## Lo que necesita hacer la Persona 1 / Persona 4

La parte más importante pendiente está en el servidor del juego y en la lógica del defensor.

- Implementar el protocolo del juego.
- Recibir y responder comandos del atacante.
- Controlar al defensor.
- Validar distancia, mapa y recursos.
- Manejar defensa contra ataques.
- Enviar estados claros como `OK`, `ERROR`, `ATTACK_STARTED`, `DEFEND_SUCCESS` y `GAME_OVER`.

## Resumen rápido para el equipo

- **Persona 2:** listo.
- **Persona 3:** listo a nivel cliente.
- **Persona 1 / Persona 4:** falta la parte real del juego y del defensor.
- **Estado actual:** el multijugador real todavía no está completo porque falta levantar el servidor del juego.

## Cómo ejecutar Persona 2

```bash
python run.py
```

La app queda en `http://127.0.0.1:5000`.
