
import { useEffect } from 'react'
import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet'
import { Link } from 'react-router'
import type { LatLngBoundsExpression } from 'leaflet'
import type { Station } from '../../services/stationService'

interface HydroMapProps {
  stations: Station[]
}

function MapBounds({ stations }: HydroMapProps) {
  const map = useMap()

  useEffect(() => {
    const validStations = stations.filter(
      (station) =>
        station.latitude !== null &&
        station.longitude !== null &&
        Number.isFinite(station.latitude) &&
        Number.isFinite(station.longitude) &&
        station.latitude >= -90 &&
        station.latitude <= 90 &&
        station.longitude >= -180 &&
        station.longitude <= 180
    )

    if (validStations.length > 0) {
      const bounds: LatLngBoundsExpression = validStations.map(
        (station) => [station.latitude!, station.longitude!]
      )

      map.fitBounds(bounds, { padding: [40, 40], maxZoom: 12 })
    }
  }, [stations, map])

  return null
}

function HydroMap({ stations }: HydroMapProps) {
  const validStations = stations.filter(
    (station) =>
      station.latitude !== null &&
      station.longitude !== null &&
      Number.isFinite(station.latitude) &&
      Number.isFinite(station.longitude) &&
      station.latitude >= -90 &&
      station.latitude <= 90 &&
      station.longitude >= -180 &&
      station.longitude <= 180
  )

  return (
    <div className="w-full overflow-hidden rounded-xl border border-slate-200">
      <MapContainer
        center={[45.08, 3.8]}
        zoom={9}
        scrollWheelZoom
        style={{ height: 'calc(100vh - 190px)', minHeight: '500px', width: '100%' }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.ign.fr/">IGN</a>'
          url="https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
        />

        <MapBounds stations={validStations} />

        {validStations.map((station) => (
          <CircleMarker
            key={station.code}
            center={[station.latitude!, station.longitude!]}
            radius={8}
            pathOptions={{
              color: '#ffffff',
              weight: 2,
              fillColor: station.is_active ? '#16a34a' : '#dc2626',
              fillOpacity: 0.9,
            }}
          >
            <Popup>
              <div className="min-w-[190px] space-y-2">
                <h3 className="font-semibold text-slate-900">
                  {station.name}
                </h3>

                <p className="text-sm text-slate-600">
                  {station.river || station.site_name || 'Cours d’eau non renseigné'}
                </p>

                <p className="text-sm text-slate-600">
                  {station.municipality || 'Commune inconnue'}
                </p>

                <p className="text-sm">
                  État :{' '}
                  <span
                    className={
                      station.is_active
                        ? 'font-semibold text-green-700'
                        : 'font-semibold text-red-700'
                    }
                  >
                    {station.is_active ? 'En service' : 'Hors service'}
                  </span>
                </p>

                <Link
                  to={`/stations/${station.code}`}
                  className="inline-block text-sm font-medium text-blue-600 hover:underline"
                >
                  Consulter la station →
                </Link>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  )
}

export default HydroMap
