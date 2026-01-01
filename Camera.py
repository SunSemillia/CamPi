"""
Camera.py - Module de streaming vidéo pour Raspberry Pi

Ce module gère la capture vidéo via libcamera et le streaming RTMP via FFmpeg.
Il supporte la reconnexion automatique et l'intégration Home Assistant.

Pipeline:
    libcamera-vid (H264) → stdout → FFmpeg → RTMP server

Usage:
    import Camera
    Camera.launch_record(config)  # Démarre le streaming
    Camera.stop_recording()       # Arrête proprement
"""

import subprocess
import threading
import logging
import time
import requests

# Event pour signaler l'arrêt depuis le thread principal
stop_event = threading.Event()
logger = logging.getLogger(__name__)


def stop_recording():
    """
    Signale au thread de streaming de s'arrêter proprement.
    Appelé depuis le main thread lors de la réception de SIGINT/SIGTERM.
    """
    stop_event.set()


def notify_homeassistant(config, message, state="error"):
    """
    Envoie une mise à jour de statut à Home Assistant via l'API REST.
    
    Args:
        config: Configuration contenant les paramètres HomeAssistant
        message: Message descriptif de l'état
        state: État du stream ("streaming", "error", "offline")
    """
    ha = config["HomeAssistant"]
    if ha.getboolean("Enabled", fallback=False):
        try:
            url = f"{ha['Url']}/api/states/sensor.{ha['EntityPrefix']}_status"
            headers = {"Authorization": f"Bearer {ha['Token']}", "Content-Type": "application/json"}
            logger.debug(f"Sending to Home Assistant: state={state}, message={message}")
            requests.post(url, json={"state": state, "attributes": {"message": message}}, headers=headers, timeout=5)
        except Exception as e:
            logger.warning(f"Failed to notify Home Assistant: {e}")


def launch_record(config, max_retries=5, retry_delay=10):
    """
    Lance le streaming vidéo vers le serveur RTMP.
    
    Cette fonction crée un pipeline libcamera-vid → FFmpeg pour capturer
    la vidéo en H264 et l'envoyer via RTMP. En cas d'échec, elle retente
    automatiquement jusqu'à max_retries fois.
    
    Args:
        config: ConfigParser contenant les sections Global, Video, HomeAssistant
        max_retries: Nombre maximum de tentatives en cas d'échec (default: 5)
        retry_delay: Délai en secondes entre les tentatives (default: 10)
    
    Note:
        Cette fonction bloque jusqu'à l'arrêt du stream (stop_event ou échec).
        Elle doit être exécutée dans un thread séparé.
    """
    # Construction de l'URL RTMP: rtmp://server/app/stream
    rtmp_url = f"rtmp://{config['Global']['CentralServerDns']}/{config['Global']['ApplicationName']}/{config['Global']['CameraName']}"
    video = config["Video"]
    
    logger.debug(f"Video config: {dict(video)}")
    logger.debug(f"RTMP URL: {rtmp_url}")
    
    # Commande libcamera-vid : capture H264 avec encodage hardware (GPU VideoCore)
    # -t 0 : durée infinie
    # --intra : intervalle keyframe pour permettre les coupures propres
    # --inline : SPS/PPS inline pour compatibilité streaming
    # --output - : sortie sur stdout pour le pipe vers FFmpeg
    libcamera_cmd = [
        "libcamera-vid",
        "-t", "0",
        "--width", video["Width"],
        "--height", video["Height"],
        "--nopreview",
        "--rotation", video["Rotation"],
        "--tuning-file", video["TuningFile"],
        "--codec", "h264",
        "--hdr", video["HDR"],
        "--framerate", video["Framerate"],
        "-b", video["Bitrate"],
        "--autofocus-mode", video["AutoFocusMode"],
        "--intra", video["Intra"],
        "--profile", video["Profile"],
        "-n",
        "--inline",
        "--output", "-"
    ]
    
    # Commande FFmpeg : muxing H264 vers FLV/RTMP
    # -c:v copy : pas de ré-encodage vidéo (passthrough)
    # -fflags +genpts : génère les timestamps manquants
    # -use_wallclock_as_timestamps : synchronise avec l'horloge système
    ffmpeg_cmd = [
        "ffmpeg",
        "-f", "h264",
        "-i", "-",
        "-c:v", "copy",
        "-c:a", "aac",
        "-b:a", "128k",
        "-ar", "44100",
        "-fflags", "+genpts",
        "-use_wallclock_as_timestamps", "1",
        "-f", "flv",
        rtmp_url
    ]
    
    # Boucle principale avec reconnexion automatique
    attempt = 0
    while not stop_event.is_set() and attempt < max_retries:
        libcamera_proc = None
        ffmpeg_proc = None
        
        try:
            logger.info(f"Starting stream to {rtmp_url} (attempt {attempt + 1}/{max_retries})")
            notify_homeassistant(config, "Stream started", "streaming")
            
            logger.debug(f"libcamera command: {' '.join(libcamera_cmd)}")
            logger.debug(f"ffmpeg command: {' '.join(ffmpeg_cmd)}")
            
            libcamera_proc = subprocess.Popen(libcamera_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            ffmpeg_proc = subprocess.Popen(ffmpeg_cmd, stdin=libcamera_proc.stdout, stderr=subprocess.DEVNULL)
            libcamera_proc.stdout.close()
            
            logger.debug(f"Processes started: libcamera={libcamera_proc.pid}, ffmpeg={ffmpeg_proc.pid}")
            
            while ffmpeg_proc.poll() is None:
                if stop_event.wait(timeout=1.0):
                    logger.info("Stop signal received, shutting down...")
                    break
            
            return_code = ffmpeg_proc.poll()
            if return_code is not None and return_code != 0 and not stop_event.is_set():
                attempt += 1
                logger.warning(f"Stream failed with code {return_code}, retry in {retry_delay}s...")
                notify_homeassistant(config, f"Stream failed (code {return_code}), retrying...", "error")
                time.sleep(retry_delay)
            else:
                break
                
        except Exception as exc:
            attempt += 1
            logger.error(f"Streaming error: {exc}")
            notify_homeassistant(config, f"Streaming error: {exc}", "error")
            time.sleep(retry_delay)
            
        finally:
            if ffmpeg_proc and ffmpeg_proc.poll() is None:
                logger.debug(f"Terminating ffmpeg process {ffmpeg_proc.pid}")
                ffmpeg_proc.terminate()
                ffmpeg_proc.wait()
            if libcamera_proc and libcamera_proc.poll() is None:
                logger.debug(f"Terminating libcamera process {libcamera_proc.pid}")
                libcamera_proc.terminate()
                libcamera_proc.wait()
    
    if attempt >= max_retries:
        logger.error("Max retries reached, giving up")
        notify_homeassistant(config, "Stream stopped after max retries", "offline")
    else:
        notify_homeassistant(config, "Stream stopped", "offline")
    
    logger.info("Recording stopped")
 
