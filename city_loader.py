import aiohttp
import json
import os

CACHE_DIR = "cache"
CACHE_FILE = os.path.join(CACHE_DIR, "cities.json")

# API со списком городов
CITIES_URL = "https://api.travelpayouts.com/data/ru/cities.json"


async def download_cities():
    """
    Загружает список городов из API
    и сохраняет локально.
    """

    os.makedirs(CACHE_DIR, exist_ok=True)

    async with aiohttp.ClientSession() as session:
        async with session.get(CITIES_URL) as response:

            if response.status != 200:
                print("❌ Ошибка загрузки городов")
                return {}

            data = await response.json(content_type=None)

            cities = {}

            for city in data:

                name_ru = city.get("name", "").lower().strip()
                name_en = city.get("name_translations", {}).get("en", "").lower().strip()
                code = city.get("code")

                if not code:
                    continue

                # Русское название
                if name_ru:
                    cities[name_ru] = code

                # Английское название
                if name_en:
                    cities[name_en] = code

            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(cities, f, ensure_ascii=False, indent=4)

            print(f"✅ Загружено городов: {len(cities)}")

            return cities


def load_cached_cities():
    """
    Загружает города из кэша.
    """

    if not os.path.exists(CACHE_FILE):
        return {}

    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)