#!/usr/bin/env python3
"""Punto de entrada del servidor de identidad."""

from identity_server import app, init_db, logger, LOG_FILE, DB_FILE, PORT


def main():
    logger.info("=" * 80)
    logger.info("INICIANDO SERVIDOR DE IDENTIDAD")
    logger.info("=" * 80)

    init_db()

    logger.info(f"Servidor escuchando en http://localhost:{PORT}")
    logger.info(f"Logs guardados en: {LOG_FILE}")
    logger.info(f"Base de datos: {DB_FILE}")
    logger.info("=" * 80)

    app.run(host='0.0.0.0', port=PORT, debug=False)


if __name__ == '__main__':
    main()
