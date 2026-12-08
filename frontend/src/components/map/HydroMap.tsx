
import { useCallback, useEffect, useState } from 'react'
import {
  CircleMarker,
  MapContainer,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet'
import { GeoJSON } from 'react-leaflet'
import { Link } from 'react-router'
import type { LatLngBoundsExpression } from 'leaflet'
import type { Feature, Geometry } from 'geojson'

import type { Station } from '../../services/stationService'
import {
  getRivers,
} from '../../services/riverService'
import type {
  RiverCollection,
} from '../../services/riverService'

interface HydroMapProps {
  stations: Station[]
}

interface RiverProperties {
  toponyme?: string | null
  code_hydrographique?: string | null
  caractere_permanent?: string | null
  importance?: number | null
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

function RiversLayer() {
  const map = useMap()

  const [rivers, setRivers] = useState<RiverCollection | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadRivers = useCallback(async (signal: AbortSignal) => {
    const bounds = map.getBounds()

    try {
      setError(null)

      const data = await getRivers(
        {
          west: bounds.getWest(),
          south: bounds.getSouth(),
          east: bounds.getEast(),
          north: bounds.getNorth(),
        },
        signal
      )

      if (!signal.aborted) {
        setRivers(data)
      }
    } catch (err) {
      if (!signal.aborted) {
        console.error('Erreur chargement des cours d’eau :', err)
        setError('Impossible de charger les cours d’eau.')
      }
    }
  }, [map])

  useEffect(() => {
    let controller: AbortController | null = null
    let timeout: ReturnType<typeof setTimeout>

    const refreshRivers = () => {
      clearTimeout(timeout)
      controller?.abort()

      controller = new AbortController()

      // Petit délai pour éviter trop de requêtes pendant le déplacement
      timeout = setTimeout(() => {
        loadRivers(controller!.signal)
      }, 400)
    }

    // Premier chargement
    refreshRivers()

    // Rechargement après déplacement ou zoom
    map.on('moveend', refreshRivers)

    return () => {
      clearTimeout(timeout)
      controller?.abort()
      map.off('moveend', refreshRivers)
    }
  }, [map, loadRivers])

  return (
    <>
      {rivers && (
        <GeoJSON
          key={JSON.stringify(map.getBounds().toBBoxString())}
          data={rivers}
          style={() => ({
            color: '#2563eb',
            weight: 2,
            opacity: 0.85,
          })}
          onEachFeature={(feature: Feature<Geometry, RiverProperties>, layer) => {
            const properties = feature.properties

            const name =
              properties?.toponyme || 'Cours d’eau sans nom'

            const code =
              properties?.code_hydrographique

            const permanent =
              properties?.caractere_permanent

            const importance =
              properties?.importance

            const popup = document.createElement('div')
            popup.className = 'min-w-[180px] space-y-1'

            const title = document.createElement('strong')
            title.textContent = name
            popup.appendChild(title)

            if (code) {
              const codeElement = document.createElement('p')
              codeElement.textContent = `Code hydrographique : ${code}`
              popup.appendChild(codeElement)
            }

            if (permanent) {
              const permanentElement = document.createElement('p')
              permanentElement.textContent = `Permanence : ${permanent}`
              popup.appendChild(permanentElement)
            }

            if (importance !== null && importance !== undefined) {
              const importanceElement = document.createElement('p')
              importanceElement.textContent = `Importance : ${importance}`
              popup.appendChild(importanceElement)
            }

            layer.bindPopup(popup)
          }}
        />
      )}

      {error && (
        <></>
      )}
    </>
  )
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
        style={{
          height: 'calc(100vh - 190px)',
          minHeight: '500px',
          width: '100%',
        }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.ign.fr/">IGN</a>'
          url="https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
        />

        <MapBounds stations={validStations} />

        <RiversLayer />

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
