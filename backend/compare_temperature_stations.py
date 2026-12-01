
import math
import requests

from sqlalchemy import select

from app.db.database import SessionLocal
from app.models.station import Station


URL = "https://hubeau.eaufrance.fr/api/v1/temperature/station"


def calculate_distance(lat1, lon1, lat2, lon2):
    """Calcule la distance entre deux coordonnées GPS en kilomètres."""

    radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return radius * 2 * math.asin(math.sqrt(a))


# 1. Récupération des stations de température

response = requests.get(
    URL,
    params={
        "format": "json",
        "code_departement": "43",
        "size": 200
    },
    timeout=30
)

response.raise_for_status()

temperature_stations = response.json()["data"]


# 2. Récupération de nos stations hydrométriques

with SessionLocal() as db:
    hydrometric_stations = db.scalars(
        select(Station)
    ).all()

    hydrometric_stations = [
        {
            "code": s.code,
            "name": s.name,
            "river": s.river,
            "latitude": s.latitude,
            "longitude": s.longitude
        }
        for s in hydrometric_stations
        if s.latitude is not None and s.longitude is not None
    ]


print("\n========================================")
print("COMPARAISON DES STATIONS DE TEMPERATURE")
print("========================================")

print("Stations hydrométriques :", len(hydrometric_stations))
print("Stations de température :", len(temperature_stations))


# 3. Recherche de la station hydrométrique la plus proche
# pour chaque station de température

print("\n--- STATIONS DE TEMPERATURE ET STATIONS HYDROMETRIQUES ---")

for temp in temperature_stations:

    nearest = None
    min_distance = float("inf")

    for hydro in hydrometric_stations:

        distance = calculate_distance(
            float(temp["latitude"]),
            float(temp["longitude"]),
            float(hydro["latitude"]),
            float(hydro["longitude"])
        )

        if distance < min_distance:
            min_distance = distance
            nearest = hydro

    if nearest:
        print(
            f"\n{temp['libelle_station']}"
            f"\n  Code température : {temp['code_station']}"
            f"\n  Station HydroMonitor : {nearest['name']}"
            f"\n  Code hydrométrique : {nearest['code']}"
            f"\n  Distance : {min_distance:.2f} km"
            f"\n  Rivière : {nearest['river']}"
        )


# 4. Recherche des stations de température
# proches de chaque station hydrométrique

print("\n--- STATIONS HYDROMETRIQUES ET TEMPERATURES PROCHES ---")

for hydro in hydrometric_stations:

    matches = []

    for temp in temperature_stations:

        distance = calculate_distance(
            float(hydro["latitude"]),
            float(hydro["longitude"]),
            float(temp["latitude"]),
            float(temp["longitude"])
        )

        if distance <= 20:
            matches.append((distance, temp))

    matches.sort(key=lambda item: item[0])

    if matches:
        print(
            f"\n{hydro['name']} ({hydro['code']})"
        )

        for distance, temp in matches:
            print(
                f"  {temp['libelle_station']} "
                f"({distance:.2f} km)"
            )


print("\nComparaison terminée.")
