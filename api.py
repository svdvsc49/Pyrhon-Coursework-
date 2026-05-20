import requests
from config import TP_TOKEN

BASE_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"

AIRLINES_RU = {
    "SU": "Аэрофлот",
    "S7": "S7 Airlines",
    "UT": "ЮТэйр",
    "DP": "Победа",
    "FV": "Россия",
    "U6": "Уральские авиалинии",
    "TK": "Turkish Airlines",
    "EK": "Emirates",
    "LH": "Lufthansa"
}


def get_airline_name_russian(code):
    return AIRLINES_RU.get(code, code)


def prepare_tickets(tickets):
    for ticket in tickets:
        airline = ticket.get("airline")

        if airline:
            ticket["airline_ru"] = get_airline_name_russian(airline)

    return tickets


def search_tickets(
        origin,
        destination,
        depart_date=None,
        return_date=None,
        currency="rub",
        direct=False,
        baggage=False
):
    headers = {
        "X-Access-Token": TP_TOKEN
    }

    params = {
        "origin": origin,
        "destination": destination,
        "currency": currency,
        "sorting": "price",
        "direct": str(direct).lower(),
        "bags_count": 1 if baggage else 0,
        "limit": 10
    }

    if depart_date:
        params["departure_at"] = depart_date

    if return_date:
        params["return_at"] = return_date

    response = requests.get(
        BASE_URL,
        headers=headers,
        params=params
    )

    if response.status_code != 200:
        print("❌ Ошибка API:", response.text)
        return []

    data = response.json()

    return prepare_tickets(
        data.get("data", [])
    )