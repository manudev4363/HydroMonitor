import { useCallback, useEffect, useState } from 'react'

import {
  getHubeauHealth,
} from '../../services/healthService'

import type {
  ServiceHealth,
} from '../../services/healthService'

type HealthState = 'loading' | 'available' | 'unavailable' | 'error'

function ServiceStatus() {
  const [health, setHealth] = useState<ServiceHealth | null>(null)
  const [status, setStatus] = useState<HealthState>('loading')
  const [checking, setChecking] = useState(false)
  const [lastChecked, setLastChecked] = useState<Date | null>(null)

  const checkHealth = useCallback(async () => {
    setChecking(true)

    try {
      const result = await getHubeauHealth()

      setHealth(result)
      setStatus(result.status)

    } catch (error) {
      console.error(
        'Erreur lors de la vérification de Hub\'Eau :',
        error
      )

      setHealth(null)
      setStatus('error')

    } finally {
      setLastChecked(new Date())
      setChecking(false)
    }
  }, [])

  // Vérification initiale et actualisation automatique
  useEffect(() => {
    const initialTimeout = window.setTimeout(() => {
        void checkHealth()
    }, 0)

    const interval = window.setInterval(() => {
        void checkHealth()
    }, 60_000)

    return () => {
        window.clearTimeout(initialTimeout)
        window.clearInterval(interval)
    }
  }, [checkHealth])

  const statusConfig = {
    loading: {
      label: 'Vérification...',
      color: 'bg-gray-100 text-gray-600',
      indicator: 'bg-gray-400',
    },
    available: {
      label: 'Disponible',
      color: 'bg-green-100 text-green-700',
      indicator: 'bg-green-500',
    },
    unavailable: {
      label: 'Indisponible',
      color: 'bg-red-100 text-red-700',
      indicator: 'bg-red-500',
    },
    error: {
      label: 'Erreur de connexion',
      color: 'bg-orange-100 text-orange-700',
      indicator: 'bg-orange-500',
    },
  }

  const currentStatus = statusConfig[status]

  const formattedLastChecked = lastChecked
    ? new Intl.DateTimeFormat('fr-FR', {
        dateStyle: 'short',
        timeStyle: 'medium',
      }).format(lastChecked)
    : 'En attente'

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">

      {/* En-tête */}
      <div className="flex items-center justify-between gap-3">

        <div>
          <h2 className="text-lg font-semibold text-gray-900">
            Supervision des services
          </h2>

          <p className="mt-1 text-sm text-gray-500">
            État des services externes utilisés par HydroMonitor.
          </p>
        </div>

        <span
          className={`rounded-full px-3 py-1 text-xs font-medium ${currentStatus.color}`}
        >
          {currentStatus.label}
        </span>

      </div>

      {/* Service Hub'Eau */}
      <div className="mt-5 rounded-lg border border-gray-200 p-4">

        <div className="flex items-center justify-between">

          <div className="flex items-center gap-3">

            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-xl">
              🌐
            </div>

            <div>
              <h3 className="font-semibold text-gray-900">
                API Hub'Eau
              </h3>

              <p className="text-xs text-gray-500">
                Service hydrométrique externe
              </p>
            </div>

          </div>

          <span
            className={`h-3 w-3 rounded-full ${currentStatus.indicator}`}
            aria-label={currentStatus.label}
            title={currentStatus.label}
          />

        </div>

        {/* Temps de réponse */}
        <div className="mt-5">

          <p className="text-sm text-gray-500">
            Temps de réponse
          </p>

          <p className="mt-1 text-2xl font-bold text-gray-900">
            {status === 'available' &&
                health &&
                health.response_time_ms !== null
                ? `${health.response_time_ms} ms`
                : '—'}
          </p>

        </div>

        {/* Dernière vérification */}
        <div className="mt-4 border-t border-gray-100 pt-3">

          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">

            <span className="text-xs text-gray-500">
              Dernière vérification
            </span>

            <span className="text-xs font-medium text-gray-700">
              {formattedLastChecked}
            </span>

          </div>

          <div className="mt-2 flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">

            <span className="text-xs text-gray-500">
              Actualisation automatique
            </span>

            <span className="text-xs font-medium text-gray-700">
              Toutes les 60 secondes
            </span>

          </div>

        </div>

        {/* Action manuelle */}
        <button
          type="button"
          onClick={() => void checkHealth()}
          disabled={checking}
          className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span className={checking ? 'animate-spin' : ''}>
            ↻
          </span>

          {checking ? 'Vérification en cours...' : 'Vérifier maintenant'}
        </button>

      </div>

      {status === 'error' && (
        <p className="mt-3 text-xs text-orange-700">
          Impossible de contacter HydroMonitor pour vérifier
          la disponibilité de Hub'Eau.
        </p>
      )}

    </div>
  )
}

export default ServiceStatus