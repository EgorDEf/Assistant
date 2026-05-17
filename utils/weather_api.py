import requests

from . import maps_api


WEATHER_URL = 'https://api.open-meteo.com/v1/forecast'

# Коды WMO и их описание на русском.
WMO_CODE_RU = {
    0: 'ясно',
    1: 'преимущественно ясно',
    2: 'переменная облачность',
    3: 'пасмурно',
    45: 'туман',
    48: 'изморозь',
    51: 'лёгкая морось',
    53: 'морось',
    55: 'сильная морось',
    56: 'ледяная морось',
    57: 'сильная ледяная морось',
    61: 'небольшой дождь',
    63: 'дождь',
    65: 'сильный дождь',
    66: 'ледяной дождь',
    67: 'сильный ледяной дождь',
    71: 'небольшой снег',
    73: 'снег',
    75: 'сильный снег',
    77: 'снежная крупа',
    80: 'ливень',
    81: 'сильный ливень',
    82: 'очень сильный ливень',
    85: 'небольшой снегопад',
    86: 'сильный снегопад',
    95: 'гроза',
    96: 'гроза с градом',
    99: 'сильная гроза с градом',
}


def get_weather(city):
    coords = maps_api.get_coordinates(city)
    if not coords:
        return None
    lon, lat = coords

    params = {
        'latitude': lat,
        'longitude': lon,
        'current': 'temperature_2m,relative_humidity_2m,weather_code',
    }

    try:
        response = requests.get(WEATHER_URL, params=params, timeout=5)
    except requests.RequestException:
        return None
    if not response:
        return None

    try:
        current = response.json()['current']
    except (KeyError, ValueError, TypeError):
        return None

    code = current.get('weather_code')
    return {
        'temperature': round(current.get('temperature_2m')) if current.get('temperature_2m') is not None else None,
        'humidity': current.get('relative_humidity_2m'),
        'condition': WMO_CODE_RU.get(code, 'неизвестно'),
    }
