#!/usr/bin/env python3
"""
main.py - Point d'entrée de l'application Pi-Camera

Ce script initialise et coordonne les différents modules:
    - Camera: streaming vidéo RTMP
    - Sensor: lecture température/humidité (optionnel)

Usage:
    sudo python3 main.py
    
    Ou via systemd:
    sudo systemctl start pi-camera

Signaux:
    SIGINT (Ctrl+C): Arrêt propre
    SIGTERM: Arrêt propre (utilisé par systemd)
"""

import configparser
import logging
import signal
import sys
import threading

import Sensor
import Camera
from config_validator import validate_and_log, print_config_summary, ConfigError

# Chemin du fichier de configuration
CONFIG_PATH = '/opt/Pi-Camera/config.ini'

# Chargement de la configuration
config = configparser.ConfigParser()
config.read(CONFIG_PATH)

# Configuration du logging avec le niveau défini dans config.ini
log_level = getattr(logging, config.get("Global", "LogLevel", fallback="INFO").upper(), logging.INFO)
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=log_level,
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)


def signal_handler(sig, frame):
    """
    Gestionnaire des signaux d'arrêt (SIGINT, SIGTERM).
    Signale à tous les threads de s'arrêter proprement.
    """
    logger.info("Shutdown signal received")
    Camera.stop_recording()
    Sensor.stop_sensor()


if __name__ == "__main__":
    # Enregistrement des gestionnaires de signaux
    signal.signal(signal.SIGINT, signal_handler)   # Ctrl+C
    signal.signal(signal.SIGTERM, signal_handler)  # systemctl stop
    
    logger.info("Starting Pi-Camera")
    
    # Validation de la configuration avant démarrage
    try:
        validate_and_log(config)
        print_config_summary(config)
    except ConfigError as e:
        logger.critical(f"Impossible de démarrer: {e}")
        sys.exit(1)
    
    # Création des threads pour chaque module
    camera_thread = threading.Thread(
        target=Camera.launch_record,
        args=(config,),
        name="CameraThread"
    )
    sensor_thread = threading.Thread(
        target=Sensor.launch_sensor,
        args=(config,),
        name="SensorThread"
    )
    
    # Démarrage des threads
    camera_thread.start()
    sensor_thread.start()
    
    # Attente de la fin des threads (bloque jusqu'à l'arrêt)
    camera_thread.join()
    sensor_thread.join()
    
    logger.info("Pi-Camera stopped")
    

