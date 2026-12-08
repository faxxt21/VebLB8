import os
import re
from pathlib import Path
import requests

BASE_URL = "https://api.thecatapi.com/v1"
IMAGE_CDN = "https://cdn2.thecatapi.com/images/{}.jpg"
TIMEOUT = 5
MAX_QUERY_LENGTH = 40
KEY_FILE = Path(__file__).with_name("api_key.txt")

class InvalidQueryError(ValueError):
    pass

#помилка, якщо ключ TheCatAPI відсутній або сервіс його відхилив
class ApiKeyError(Exception):
    pass

#повертає ключ зі змінної CAT_API_KEY або з файлу api_key.txt
def get_api_key():
    key = os.environ.get("CAT_API_KEY", "").strip()
    if not key and KEY_FILE.exists():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        raise ApiKeyError(
            "Не налаштовано ключ API TheCatAPI. "
            "Збережіть ключ у файл api_key.txt поруч з app.py."
        )
    return key

#виконує GET-запит до TheCatAPI з ключем у заголовку x-api-key
def _get(url, params=None):
    response = requests.get(
        url,
        params=params,
        headers={"x-api-key": get_api_key()},
        timeout=TIMEOUT,
    )
    if response.status_code in (401, 403):
        raise ApiKeyError("Ключ API TheCatAPI недійсний або відхилений сервісом.")
    return response

#повертає очищений запит, якщо він валідний, або викликає помилку, якщо ні
def validate_query(query):
    query = " ".join((query or "").split())
    if not query:
        raise InvalidQueryError("Введіть назву породи.")
    if len(query) > MAX_QUERY_LENGTH:
        raise InvalidQueryError(
            f"Запит задовгий (максимум {MAX_QUERY_LENGTH} символів)."
        )
    # літери, розділені одним пробілом, апострофом або дефісом
    if not re.fullmatch(r"[^\W\d_]+(?:[ '\-][^\W\d_]+)*", query):
        raise InvalidQueryError("Використовуйте лише літери, пробіли та дефіси.")
    return query

#додає одиницю виміру до значення
def _with_unit(value, unit):
    if not value:
        return "Невідомо"
    return f"{str(value).replace(' - ', '–')} {unit}"

#повертає відповідь апі на внутрішню структуру застосунку
def normalize_breed(raw):
    image = raw.get("image") or {}
    image_url = image.get("url") or ""
    if not image_url and raw.get("reference_image_id"):
        image_url = IMAGE_CDN.format(raw["reference_image_id"])
    weight = (raw.get("weight") or {}).get("metric")
    return {
        "external_id": str(raw.get("id", "")),
        "name": raw.get("name") or "Без назви",
        "origin": raw.get("origin") or "Невідомо",
        "temperament": raw.get("temperament") or "Не вказано",
        "description": raw.get("description") or "Опис відсутній",
        "life_span": _with_unit(raw.get("life_span"), "років"),
        "weight": _with_unit(weight, "кг"),
        "image_url": image_url,
        "wikipedia_url": raw.get("wikipedia_url") or "",
    }

#шукає породу за назвою
def search_breeds(query):
    response = _get(f"{BASE_URL}/breeds/search", {"q": query, "attach_image": 1})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("Некоректна відповідь зовнішнього API")
    return [
        normalize_breed(item)
        for item in data
        if isinstance(item, dict) and item.get("id")
    ]

#повертає породу за її айді
def get_breed_by_id(breed_id):
    if not re.fullmatch(r"[A-Za-z0-9]{1,10}", str(breed_id)):
        return None
    response = _get(f"{BASE_URL}/breeds/{breed_id}")
    if response.status_code in (400, 404):
        return None
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or not data.get("id"):
        return None
    return normalize_breed(data)