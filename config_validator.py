"""Validation de la configuration au démarrage"""
import logging

logger = logging.getLogger(__name__)


class ConfigError(Exception):
    """Erreur de configuration"""
    pass


# Définition des paramètres requis par section
REQUIRED_CONFIG = {
    "Global": {
        "required": ["CameraName", "CentralServerDns", "ApplicationName"],
        "optional": {"LogLevel": "Info"}
    },
    "Video": {
        "required": ["Width", "Height", "Framerate", "Bitrate", "Intra", "Profile", 
                     "HDR", "Rotation", "AutoFocusMode", "TuningFile"],
        "optional": {}
    },
    "HomeAssistant": {
        "required": [],
        "optional": {"Enabled": "false", "Url": "", "Token": "", "EntityPrefix": "pi_camera"},
        "conditional": {
            "Enabled": ["Url", "Token"]  # Si Enabled=true, ces champs sont requis
        }
    },
    "Sensor": {
        "required": [],
        "optional": {"Enabled": "false", "Pin": "4", "Interval": "60"}
    }
}

# Validation des types et valeurs
VALIDATORS = {
    "Video": {
        "Width": lambda v: v.isdigit() and 640 <= int(v) <= 4096,
        "Height": lambda v: v.isdigit() and 480 <= int(v) <= 2160,
        "Framerate": lambda v: v.isdigit() and 1 <= int(v) <= 120,
        "Bitrate": lambda v: v.isdigit() and 500000 <= int(v) <= 25000000,
        "Intra": lambda v: v.isdigit() and 1 <= int(v) <= 300,
        "Profile": lambda v: v in ["baseline", "main", "high"],
        "HDR": lambda v: v in ["0", "1"],
        "Rotation": lambda v: v in ["0", "90", "180", "270"],
    },
    "Sensor": {
        "Pin": lambda v: v.isdigit() and int(v) in [4, 17, 22, 27],
        "Interval": lambda v: v.isdigit() and 10 <= int(v) <= 3600,
    }
}


def validate_config(config):
    """
    Valide la configuration et retourne les erreurs trouvées.
    
    Args:
        config: ConfigParser object
        
    Returns:
        list: Liste des erreurs (vide si tout est OK)
    """
    errors = []
    warnings = []
    
    for section, rules in REQUIRED_CONFIG.items():
        # Vérifier que la section existe
        if not config.has_section(section):
            if rules["required"]:
                errors.append(f"Section [{section}] manquante")
            continue
        
        section_config = config[section]
        
        # Vérifier les paramètres requis
        for param in rules["required"]:
            if param not in section_config or not section_config[param].strip():
                errors.append(f"[{section}] Paramètre requis manquant: {param}")
        
        # Vérifier les paramètres conditionnels
        if "conditional" in rules:
            for condition_param, dependent_params in rules["conditional"].items():
                if section_config.getboolean(condition_param, fallback=False):
                    for param in dependent_params:
                        if param not in section_config or not section_config[param].strip():
                            errors.append(f"[{section}] Paramètre requis quand {condition_param}=true: {param}")
        
        # Valider les types et valeurs
        if section in VALIDATORS:
            for param, validator in VALIDATORS[section].items():
                if param in section_config:
                    value = section_config[param]
                    if not validator(value):
                        errors.append(f"[{section}] Valeur invalide pour {param}: {value}")
    
    return errors, warnings


def validate_and_log(config):
    """
    Valide la configuration et log les résultats.
    
    Args:
        config: ConfigParser object
        
    Returns:
        bool: True si la configuration est valide
        
    Raises:
        ConfigError: Si la configuration est invalide
    """
    errors, warnings = validate_config(config)
    
    for warning in warnings:
        logger.warning(f"Config warning: {warning}")
    
    if errors:
        for error in errors:
            logger.error(f"Config error: {error}")
        raise ConfigError(f"Configuration invalide: {len(errors)} erreur(s) trouvée(s)")
    
    logger.info("Configuration validée avec succès")
    return True


def print_config_summary(config):
    """Affiche un résumé de la configuration"""
    logger.info("=== Configuration Summary ===")
    logger.info(f"Camera: {config['Global']['CameraName']}")
    logger.info(f"Server: {config['Global']['CentralServerDns']}")
    logger.info(f"Video: {config['Video']['Width']}x{config['Video']['Height']}@{config['Video']['Framerate']}fps")
    logger.info(f"Bitrate: {int(config['Video']['Bitrate'])//1000000}Mbps")
    logger.info(f"HomeAssistant: {'enabled' if config['HomeAssistant'].getboolean('Enabled', fallback=False) else 'disabled'}")
    
    if config.has_section("Sensor"):
        logger.info(f"Sensor: {'enabled' if config['Sensor'].getboolean('Enabled', fallback=False) else 'disabled'}")
    
    logger.info("=============================")
