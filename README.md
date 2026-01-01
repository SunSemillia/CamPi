# Pi-Camera

Système de streaming vidéo pour Raspberry Pi avec caméra, intégration Home Assistant et capteur de température/humidité.

## Architecture

```
┌─────────────┐     RTMP      ┌─────────────┐     RTMP      ┌─────────────┐
│  Pi Camera  │ ────────────► │    Nginx    │ ────────────► │  MotionEye  │
│  (libcamera)│               │  (RTMP/HLS) │               │ (Kubernetes)│
└─────────────┘               └─────────────┘               └─────────────┘
      │                             │
      │ H264                        │ HLS (backup)
      ▼                             ▼
┌─────────────┐               ┌─────────────┐
│   FFmpeg    │               │  Browser    │
│  (muxing)   │               │  (optional) │
└─────────────┘               └─────────────┘
```

## Fonctionnalités

- **Streaming RTMP** : Flux vidéo HD vers serveur nginx local
- **Reconnexion automatique** : Retry en cas de perte de connexion
- **Capteur DHT22** : Température et humidité (optionnel)
- **Intégration Home Assistant** : Alertes et métriques
- **Configuration centralisée** : Fichier INI avec validation
- **Logging structuré** : Niveaux DEBUG/INFO/WARNING/ERROR

## Prérequis

### Matériel
- Raspberry Pi Zero 2W (testé) ou autre modèle compatible
- Camera Module 3 NoIR Wide (IMX708) - testé
- Capteur DHT22 (optionnel)
- Connexion réseau (WiFi ou Ethernet)

### Logiciels
- Raspberry Pi OS (Bookworm ou plus récent)
- Python 3.9+
- libcamera
- FFmpeg
- Nginx avec module RTMP

## Installation

### 1. Cloner le projet
```bash
sudo mkdir -p /opt/Pi-Camera
sudo cp -r * /opt/Pi-Camera/
```

### 2. Créer l'environnement virtuel
```bash
cd /opt/Pi-Camera
python3 -m venv .
source bin/activate
pip install -r requirements.txt
```

### 3. Configurer
```bash
cp config.ini.example config.ini
nano config.ini
```

### 4. Installer le service systemd
```bash
sudo cp pi-camera.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable pi-camera   # Démarrage automatique au boot
sudo systemctl start pi-camera    # Démarrer maintenant
```

Le service attend que le réseau soit disponible avant de démarrer et redémarre automatiquement en cas d'échec (après 10 secondes).

## Configuration

### config.ini

```ini
[Global]
LogLevel = Info              # Debug, Info, Warning, Error
CameraName = camera01        # Identifiant unique de la caméra
CentralServerDns = 192.168.1.100
ApplicationName = pi         # Nom de l'application RTMP

[Video]
Width = 1920                 # 640-4096
Height = 1080                # 480-2160
Framerate = 30               # 1-120 fps
Bitrate = 5000000            # 500000-25000000 (5Mbps recommandé)
Intra = 60                   # Intervalle keyframe (2x framerate = 2sec)
Profile = baseline           # baseline, main, high
HDR = 1                      # 0 ou 1
Rotation = 0                 # 0, 90, 180, 270
AutoFocusMode = continuous   # manual, auto, continuous
TuningFile = /usr/share/libcamera/ipa/rpi/vc4/imx708_wide_noir.json

[HomeAssistant]
Enabled = false
Url = http://homeassistant.local:8123
Token = YOUR_LONG_LIVED_TOKEN
EntityPrefix = pi_camera     # Préfixe des entités HA

[Sensor]
Enabled = false
Pin = 4                      # GPIO pin (4, 17, 22, 27)
Interval = 60                # Secondes entre les relevés
```

## Utilisation

### Démarrage manuel
```bash
sudo /opt/Pi-Camera/bin/python3 /opt/Pi-Camera/main.py
```

### Via systemd
```bash
sudo systemctl start pi-camera
sudo systemctl stop pi-camera
sudo systemctl status pi-camera
journalctl -u pi-camera -f   # Logs en temps réel
```

### URL du flux
- **RTMP** : `rtmp://<IP_RASPBERRY>/pi/camera01`
- **HLS** : `http://<IP_RASPBERRY>:8080/hls/camera01.m3u8`

## Intégration Home Assistant

### Entités créées
| Entité | Description |
|--------|-------------|
| `sensor.pi_camera_status` | État du stream (streaming/error/offline) |
| `sensor.pi_camera_temperature` | Température en °C |
| `sensor.pi_camera_humidity` | Humidité en % |

### Exemple d'automatisation
```yaml
- alias: "Alerte Camera Offline"
  trigger:
    - platform: state
      entity_id: sensor.pi_camera_status
      to: "offline"
      for: "00:02:00"
  action:
    - service: notify.mobile_app
      data:
        title: "Pi Camera"
        message: "La caméra est hors ligne !"
```

## Structure du projet

```
Pi-Camera/
├── main.py              # Point d'entrée
├── Camera.py            # Gestion du streaming vidéo
├── Sensor.py            # Gestion du capteur DHT22
├── config_validator.py  # Validation de la configuration
├── config.ini           # Configuration (à créer depuis config.ini.example)
├── config.ini.example   # Template de configuration commenté
├── nginx.conf           # Configuration nginx RTMP
├── pi-camera.service    # Service systemd
├── requirements.txt     # Dépendances Python
└── README.md            # Cette documentation
```

## Dépannage

### Le stream ne démarre pas
1. Vérifier les logs : `journalctl -u pi-camera -f`
2. Tester libcamera : `libcamera-hello`
3. Vérifier la config : le validateur affiche les erreurs au démarrage

### Vidéo saccadée dans MotionEye
- Augmenter `Intra` (keyframe interval)
- Vérifier les paramètres MotionEye : "Images après" > 60

### Erreur Home Assistant
- Vérifier le token (Profil → Jetons d'accès longue durée)
- Vérifier l'URL (avec le port 8123)

## Licence

MIT
