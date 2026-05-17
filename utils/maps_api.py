import math

import requests


NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
OSM_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
USER_AGENT = 'Assistant/1.0'

EARTH_RADIUS_KM = 6371.0


def _geocode(query):
    if not query:
        return None
    params = {
        'q': query,
        'format': 'json',
        'addressdetails': 1,
        'limit': 1,
        'accept-language': 'ru',
    }
    try:
        response = requests.get(
            NOMINATIM_URL,
            params=params,
            headers={'User-Agent': USER_AGENT},
            timeout=5,
        )
    except requests.RequestException:
        return None
    if not response:
        return None
    try:
        results = response.json()
    except ValueError:
        return None
    if not results:
        return None
    return results[0]


def get_coordinates(city):
    obj = _geocode(city)
    if not obj:
        return None
    try:
        lon = float(obj['lon'])
        lat = float(obj['lat'])
    except (KeyError, ValueError):
        return None
    return lon, lat


def get_country(city):
    obj = _geocode(city)
    if not obj:
        return None
    try:
        return obj['address']['country']
    except KeyError:
        return None


def get_distance(city1, city2):
    a = get_coordinates(city1)
    b = get_coordinates(city2)
    if not a or not b:
        return None
    lon1, lat1 = map(math.radians, a)
    lon2, lat2 = map(math.radians, b)
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _deg_to_tile(lat, lon, zoom):
    lat_rad = math.radians(lat)
    n = 2 ** zoom
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def get_static_map_url(city, zoom=11, size='600,400'):
    coords = get_coordinates(city)
    if not coords:
        return None
    lon, lat = coords
    x, y = _deg_to_tile(lat, lon, zoom)
    return OSM_TILE_URL.format(z=zoom, x=x, y=y)
