
import { useCallback, useEffect, useState } from 'react'

import {
  getDatabaseHealth,
  getHubeauHealth,
} from '../../services/healthService'

import type {
  ServiceHealth,
} from '../../services/healthService'

type HealthState =
  | 'loading'
  | 'available'
  | 'unavailable'
  | 'error'

interface ServiceCardProps {
  name: string
  description: string
  icon: string
  health: ServiceHealth | null
  status: HealthState
  lastChecked: Date | null
  checking: boolean
  onCheck: () => void
}

const REFRESH_INTERVAL = 60_000

const statusConfig: Record<
  HealthState,
  {
    label: string
    color: string
    indicator: string
  }
> = {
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

function formatDate(date: Date | null): string {
  if (!date) {
    return 'En attente'
  }

  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'short',
    timeStyle: 'medium',
  }).format(date)
}

function ServiceCard({
  name,
  description,
  icon,
  health,
  status,
  lastChecked,
  checking,
  onCheck,
}: ServiceCardProps) {
  const currentStatus = statusConfig[status]

  return (
    <div className="rounded-lg border border-gray-200 p-4">

      {/* En-tête du service */}
      <div className="flex items-center justify-between gap-3">

        <div className="flex items-center gap-3">

          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-50 text-xl">
            {icon}
          </div>

          <div>
            <h3 className="font-semibold text-gray-900">
              {name}
            </h3>

            <p className="text-xs text-gray-500">
              {description}
            </p>
          </div>

        </div>

        <div className="flex items-center gap-2">

          <span
            className={`h-3 w-3 rounded-full ${currentStatus.indicator}`}
            aria-label={currentStatus.label}
            title={currentStatus.label}
          />

          <span
            className={`rounded-full px-3 py-1 text-xs font-medium ${currentStatus.color}`}
          >
            {currentStatus.label}
          </span>

        </div>

      </div>

      {/* Temps de réponse */}
      <div className="mt-5">

        <p className="text-sm text-gray-500">
          Temps de réponse
        </p>

        <p className="mt-1 text-2xl font-bold text-gray-900">
          {health?.response_time_ms !== null &&
          health?.response_time_ms !== undefined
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
            {formatDate(lastChecked)}
          </span>

        </div>

      </div>

      {/* Vérification manuelle */}
      <button
        type="button"
        onClick={onCheck}
        disabled={checking}
        className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 transition hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span className={checking ? 'animate-spin' : ''}>
          ↻
        </span>

        {checking
          ? 'Vérification en cours...'
          : 'Vérifier maintenant'}
      </button>

      {status === 'error' && (
        <p className="mt-3 text-xs text-orange-700">
          Impossible de contacter le backend pour vérifier ce service.
        </p>
      )}

    </div>
  )
}

function ServiceStatus() {
  // États indépendants de Hub'Eau
  const [hubeauHealth, setHubeauHealth] =
    useState<ServiceHealth | null>(null)

  const [hubeauStatus, setHubeauStatus] =
    useState<HealthState>('loading')

  const [hubeauLastChecked, setHubeauLastChecked] =
    useState<Date | null>(null)

  const [hubeauChecking, setHubeauChecking] =
    useState(false)

  // États indépendants de PostgreSQL Neon
  const [databaseHealth, setDatabaseHealth] =
    useState<ServiceHealth | null>(null)

  const [databaseStatus, setDatabaseStatus] =
    useState<HealthState>('loading')

  const [databaseLastChecked, setDatabaseLastChecked] =
    useState<Date | null>(null)

  const [databaseChecking, setDatabaseChecking] =
    useState(false)

  // Vérification Hub'Eau
  const checkHubeau = useCallback(async () => {
    setHubeauChecking(true)

    try {
      const result = await getHubeauHealth()

      setHubeauHealth(result)
      setHubeauStatus(result.status)
    } catch (error) {
      console.error(
        'Erreur lors de la vérification de Hub\'Eau :',
        error
      )

      setHubeauHealth(null)
      setHubeauStatus('error')
    } finally {
      setHubeauLastChecked(new Date())
      setHubeauChecking(false)
    }
  }, [])

  // Vérification PostgreSQL Neon
  const checkDatabase = useCallback(async () => {
    setDatabaseChecking(true)

    try {
      const result = await getDatabaseHealth()

      setDatabaseHealth(result)
      setDatabaseStatus(result.status)
    } catch (error) {
      console.error(
        'Erreur lors de la vérification de PostgreSQL Neon :',
        error
      )

      setDatabaseHealth(null)
      setDatabaseStatus('error')
    } finally {
      setDatabaseLastChecked(new Date())
      setDatabaseChecking(false)
    }
  }, [])

  // Vérification initiale et actualisation périodique
  // Vérification initiale et actualisation périodique
  useEffect(() => {
    const initialTimeout = window.setTimeout(() => {
      void checkHubeau()
      void checkDatabase()
    }, 0)

    const interval = window.setInterval(() => {
      void checkHubeau()
      void checkDatabase()
    }, REFRESH_INTERVAL)

    return () => {
      window.clearTimeout(initialTimeout)
      window.clearInterval(interval)
    }
  }, [checkHubeau, checkDatabase])

  // État global de la supervision
  const statuses = [hubeauStatus, databaseStatus]

  const allLoading = statuses.every(
    (status) => status === 'loading'
  )

  const allAvailable = statuses.every(
    (status) => status === 'available'
  )

  const globalStatus = allLoading
    ? {
        label: 'Vérification en cours...',
        color: 'bg-gray-100 text-gray-600',
      }
    : allAvailable
      ? {
          label: 'Tous les services disponibles',
          color: 'bg-green-100 text-green-700',
        }
      : {
          label: 'Service dégradé',
          color: 'bg-orange-100 text-orange-700',
        }

  return (
    <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">

      {/* En-tête */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">

        <div>
          <h2 className="text-lg font-semibold text-gray-900">
            Supervision des services
          </h2>

          <p className="mt-1 text-sm text-gray-500">
            État des services utilisés par HydroMonitor.
          </p>
        </div>

        <span
          className={`w-fit rounded-full px-3 py-1 text-xs font-medium ${globalStatus.color}`}
        >
          {globalStatus.label}
        </span>

      </div>

      {/* Hub'Eau */}
      <div className="mt-5">
        <ServiceCard
          name="API Hub'Eau"
          description="Service hydrométrique externe"
          icon="🌐"
          health={hubeauHealth}
          status={hubeauStatus}
          lastChecked={hubeauLastChecked}
          checking={hubeauChecking}
          onCheck={() => void checkHubeau()}
        />
      </div>

      {/* PostgreSQL Neon */}
      <div className="mt-4">
        <ServiceCard
          name="PostgreSQL Neon"
          description="Base de données distante"
          icon="🗄️"
          health={databaseHealth}
          status={databaseStatus}
          lastChecked={databaseLastChecked}
          checking={databaseChecking}
          onCheck={() => void checkDatabase()}
        />
      </div>

      {/* Fréquence d'actualisation */}
      <div className="mt-4 border-t border-gray-100 pt-3">

        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">

          <span className="text-xs text-gray-500">
            Actualisation automatique
          </span>

          <span className="text-xs font-medium text-gray-700">
            Toutes les 60 secondes
          </span>

        </div>

      </div>

    </div>
  )
}

export default ServiceStatus
