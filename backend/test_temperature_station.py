import requests

URL = "https://hubeau.eaufrance.fr/api/v1/temperature/station"

params = {
    "format": "json",
    "code_departement": "43",
    "size": 200
}

response = requests.get(URL, params=params, timeout=30)
response.raise_for_status()

result = response.json()
stations = result.get("data", [])

print("Département : Haute-Loire")
print("Nombre de stations :", len(stations))
print("Nombre total annoncé :", result.get("count"))

for station in stations:
    print(
        station.get("code_station"),
        station.get("libelle_station"),
        station.get("longitude"),
        station.get("latitude")
    )