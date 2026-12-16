
import { useEffect, useState } from 'react'
import HydroMap from '../components/map/HydroMap'
import {
  getStations,
} from '../services/stationService'
import type { Station } from '../services/stationService'

function MapHL() {
  const [stations, setStations] = useState<Station[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function loadStations() {
      try {
        setLoading(true)
        setError(null)

        const data = await getStations()
        setStations(data)
      } catch (err) {
        console.error('Erreur chargement stations :', err)
        setError('Impossible de charger les stations hydrométriques.')
      } finally {
        setLoading(false)
      }
    }

    void loadStations()
  }, [])

  const locatedStations = stations.filter(
    (station) =>
      station.latitude !== null &&
      station.longitude !== null &&
      Number.isFinite(station.latitude) &&
      Number.isFinite(station.longitude)
  )

  if (loading) {
    return <div className="p-6">Chargement des stations...</div>
  }

  if (error) {
    return <div className="p-6 text-red-600">{error}</div>
  }

  return (
    <div className="space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">
            Carte hydrométrique
          </h1>
          <p className="text-sm text-slate-500">
            Localisation des stations hydrométriques
          </p>
        </div>

        <div className="rounded-lg bg-blue-50 px-4 py-2 text-sm text-blue-800">
          <strong>{locatedStations.length}</strong> / {stations.length} stations géolocalisées
        </div>
      </div>

      <HydroMap stations={locatedStations} />

      <div className="flex flex-wrap gap-4 text-sm text-slate-600">
        <span>
          <span className="mr-1 text-green-600">●</span>
          En service
        </span>
        <span>
          <span className="mr-1 text-red-600">●</span>
          Hors service
        </span>
      </div>
    </div>
  )
}

export default MapHL
