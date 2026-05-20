from utils.city_loader import load_cached_cities

CITIES = load_cached_cities()


def refresh_cities():
    global CITIES
    CITIES = load_cached_cities()


def normalize_city_name(city_name):
    return city_name.lower().strip()


def get_iata(city_name: str):
    if not city_name:
        return None

    return CITIES.get(
        normalize_city_name(city_name)
    )


def get_city_name_by_iata(iata_code: str):
    for city, code in CITIES.items():
        if code == iata_code:
            return city.title()

    return iata_code


def is_iata_code(value: str):
    value = value.upper()

    return len(value) == 3 and value in CITIES.values()