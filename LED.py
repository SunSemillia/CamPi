import time
from datetime import datetime
import requests
import RPi.GPIO as GPIO #Importe la bibliothèque pour contrôler les GPIOs


LED = 26 #Définit le numéro du port GPIO qui alimente la led

def exit():
    GPIO.output(LED, GPIO.LOW)


def get_sunset_sunrise_hour():
    print("Retrieving sun information...")
    api_url = "https://api.sunrise-sunset.org/json?lat=47.9246389&lng=-1.7841944444444444&date=today&formatted=0&tzid=Europe/Paris"
    response = requests.get(api_url)
    json_response = response.json()
    if json_response["status"] == "OK":
        print("Sun information retrievied")
        return json_response
    else:
        raise "Error while retrieving sunset and sunrise data"


def launch_LED(config):
    GPIO.setwarnings(True) #On désactive les messages d'alerte
    GPIO.setup(LED, GPIO.OUT) #Active le contrôle du GPIO

    seconds = 0
        

    sun_info = get_sunset_sunrise_hour()
    current_dateTime = datetime.now()
    current_day = current_dateTime.day

    while True:
        try:

            if seconds == 60:
                current_dateTime = datetime.now()
                
                if current_dateTime.day != current_day:
                    sun_info = get_sunset_sunrise_hour()
                    current_day = current_dateTime.day

                if sun_info:
                    sunrise = datetime.fromisoformat(sun_info["results"]["sunrise"])
                    sunset = datetime.fromisoformat(sun_info["results"]["sunset"])
                    
                    led_state = GPIO.input(LED) #Lit l'état actuel du GPIO, vrai si allumé, faux si éteint
                    if (current_dateTime.timestamp() <= sunrise.timestamp() or current_dateTime.timestamp() >= sunset.timestamp()) and not led_state:
                        print(str(current_dateTime)+" Up")
                        GPIO.output(LED, GPIO.HIGH) #On l'allume
                    elif (current_dateTime.timestamp() <= sunrise.timestamp() or current_dateTime.timestamp() >= sunset.timestamp()) and led_state:
                        print(str(current_dateTime)+" Current time in night range and LED is up, nothing to do")
                    elif (current_dateTime.timestamp() >= sunrise.timestamp() or current_dateTime.timestamp() <= sunset.timestamp()) and not led_state:
                        print(str(current_dateTime)+" Current time in day range and LED is down, nothing to do")
                    elif (current_dateTime.timestamp() >= sunrise.timestamp() or current_dateTime.timestamp() <= sunset.timestamp()) and led_state:
                        print(str(current_dateTime)+" Down")
                        GPIO.output(LED, GPIO.LOW) #On l’éteint
                        
                    else:
                        print("Bug")
                seconds = 0

        except RuntimeError as error:
            print(error.args[0])
            continue
        except Exception as error:
            raise error

        time.sleep(1.0)
        seconds = seconds+1

