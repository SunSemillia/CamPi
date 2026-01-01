"""
Sensor.py - Module de lecture du capteur DHT22 (température/humidité)

Ce module lit périodiquement les données du capteur DHT22 connecté au GPIO
du Raspberry Pi et envoie les moyennes à Home Assistant.

Basé sur: https://RandomNerdTutorials.com/raspberry-pi-dht11-dht22-python/

Fonctionnement:
    - Lecture toutes les secondes
    - Calcul de la moyenne sur l'intervalle configuré
    - Envoi à Home Assistant via l'API REST

Usage:
    import Sensor
    Sensor.launch_sensor(config)  # Démarre la lecture
    Sensor.stop_sensor()          # Arrête proprement
"""

import time
import logging
import threading
import statistics

import board
import adafruit_dht
import requests

logger = logging.getLogger(__name__)

# Event pour signaler l'arrêt depuis le thread principal
stop_event = threading.Event()

# Instance globale du capteur DHT22
sensor = None


def stop_sensor():
    """
    Signale au thread du capteur de s'arrêter proprement.
    Appelé depuis le main thread lors de la réception de SIGINT/SIGTERM.
    """
    stop_event.set()


def exit():
    """Libère les ressources du capteur DHT22."""
    global sensor
    if sensor:
        sensor.exit()


def notify_homeassistant(config, temperature, humidity):
    """
    Envoie les données de température et humidité à Home Assistant.
    
    Crée/met à jour deux entités:
        - sensor.<prefix>_temperature (°C)
        - sensor.<prefix>_humidity (%)
    
    Args:
        config: Configuration contenant les paramètres HomeAssistant
        temperature: Température moyenne en °C
        humidity: Humidité moyenne en %
    """
    ha = config["HomeAssistant"]
    if ha.getboolean("Enabled", fallback=False):
        try:
            headers = {"Authorization": f"Bearer {ha['Token']}", "Content-Type": "application/json"}
            prefix = ha["EntityPrefix"]
            logger.debug(f"Sending to Home Assistant: temp={temperature:.1f}, humidity={humidity:.1f}")
            
            requests.post(
                f"{ha['Url']}/api/states/sensor.{prefix}_temperature",
                json={"state": round(temperature, 1), "attributes": {"unit_of_measurement": "°C", "friendly_name": "Camera Temperature"}},
                headers=headers, timeout=5
            )
            
            requests.post(
                f"{ha['Url']}/api/states/sensor.{prefix}_humidity",
                json={"state": round(humidity, 1), "attributes": {"unit_of_measurement": "%", "friendly_name": "Camera Humidity"}},
                headers=headers, timeout=5
            )
        except Exception as e:
            logger.warning(f"Failed to send to Home Assistant: {e}")


def launch_sensor(config):
    """
    Lance la lecture périodique du capteur DHT22.
    
    Lit la température et l'humidité toutes les secondes, calcule la moyenne
    sur l'intervalle configuré, puis envoie les données à Home Assistant.
    
    Args:
        config: ConfigParser contenant les sections Sensor et HomeAssistant
    
    Note:
        Cette fonction bloque jusqu'à l'arrêt (stop_event).
        Elle doit être exécutée dans un thread séparé.
        Les erreurs de lecture DHT22 sont fréquentes et gérées silencieusement.
    """
    global sensor
    
    # Vérification de la configuration
    if not config.has_section("Sensor"):
        logger.info("Sensor section not found in config")
        return
    
    sensor_config = config["Sensor"]
    if not sensor_config.getboolean("Enabled", fallback=True):
        logger.info("Sensor disabled in config")
        return
    
    # Paramètres du capteur
    pin = sensor_config.getint("Pin", fallback=4)
    interval = sensor_config.getint("Interval", fallback=60)
    
    logger.debug(f"Sensor config: pin={pin}, interval={interval}")
    
    # Mapping des numéros GPIO vers les objets board
    pin_map = {4: board.D4, 17: board.D17, 27: board.D27, 22: board.D22}
    sensor = adafruit_dht.DHT22(pin_map.get(pin, board.D4))
    
    logger.info(f"Starting sensor on GPIO{pin}, interval={interval}s")
    logger.debug(f"DHT22 sensor initialized on pin {pin}")
    
    # Accumulateurs pour le calcul de la moyenne
    seconds = 0
    temperature_list = []
    humidity_list = []

    # Boucle principale de lecture
    while not stop_event.is_set():
        try:
            temp = sensor.temperature
            hum = sensor.humidity
            
            if temp is not None and hum is not None:
                temperature_list.append(temp)
                humidity_list.append(hum)
                logger.debug(f"Reading: temp={temp:.1f}, hum={hum:.1f}, samples={len(temperature_list)}")
            
            if seconds >= interval and temperature_list:
                temperature = statistics.fmean(temperature_list)
                humidity = statistics.fmean(humidity_list)
                
                logger.info(f"Temp={temperature:.1f}°C, Humidity={humidity:.1f}%")
                notify_homeassistant(config, temperature, humidity)
                
                seconds = 0
                temperature_list.clear()
                humidity_list.clear()

        except RuntimeError as error:
            logger.debug(f"Sensor read error: {error.args[0]}")
            time.sleep(2.0)
            continue
        except Exception as error:
            logger.error(f"Sensor error: {error}")
            break

        time.sleep(1.0)
        seconds += 1
    
    logger.debug("Cleaning up sensor")
    exit()
    logger.info("Sensor stopped")

