
import { useCallback, useEffect, useState } from 'react'

import { getStations } from '../services/stationService'
import type { Station } from '../services/stationService'

import {
  getObservationStatistics,
  getObservationLast24h
} from '../services/observationService'

import type {
  ObservationStatistics,
  ObservationLast24h
} from '../services/observationService'

import {
  startImport,
  getImportStatus
} from '../services/importService'

import type {
  ImportProgress
} from '../services/importService'

// Formate une durée en heures, minutes et secondes
function formatDuration(totalSeconds: number): string {
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const seconds = totalSeconds % 60

  const formattedMinutes = String(minutes).padStart(2, '0')
  const formattedSeconds = String(seconds).padStart(2, '0')

  if (hours > 0) {
    return `${hours} h ${formattedMinutes} min ${formattedSeconds} s`
  }

  return `${formattedMinutes} min ${formattedSeconds} s`
}

function Dashboard() {
  const [stations, setStations] = useState<Station[]>([])
  const [statistics, setStatistics] =
    useState<ObservationStatistics | null>(null)

  const [observationsLast24h, setObservationsLast24h] =
    useState<ObservationLast24h | null>(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Synchronisation
  const [starting, setStarting] = useState(false)
  const [isImporting, setIsImporting] = useState(false)
  const [importId, setImportId] = useState<number | null>(null)
  const [importProgress, setImportProgress] =
    useState<ImportProgress | null>(null)

  const [syncError, setSyncError] = useState<string | null>(null)

  // Horloge utilisée pour actualiser le chronomètre
  const [currentTime, setCurrentTime] = useState(Date.now())

  // Actualisation des indicateurs
  const refreshDashboard = useCallback(async () => {
    const [
      stationsData,
      statisticsData,
      last24hData
    ] = await Promise.all([
      getStations(),
      getObservationStatistics(),
      getObservationLast24h()
    ])

    setStations(stationsData)
    setStatistics(statisticsData)
    setObservationsLast24h(last24hData)
  }, [])

  // Chargement initial du Dashboard
  useEffect(() => {
    async function loadDashboard() {
      try {
        setLoading(true)
        setError(null)

        const [
          stationsData,
          statisticsData,
          last24hData,
          importData
        ] = await Promise.all([
          getStations(),
          getObservationStatistics(),
          getObservationLast24h(),
          getImportStatus()
        ])

        setStations(stationsData)
        setStatistics(statisticsData)
        setObservationsLast24h(last24hData)

        // Reprise du suivi si un import est en cours
        if (importData.last_import) {
          setImportProgress(importData.last_import)

          if (importData.last_import.status === 'running') {
            setImportId(importData.last_import.id)
            setIsImporting(true)
          }
        }

      } catch (err) {
        console.error(err)
        setError(
          'Impossible de récupérer les données du tableau de bord.'
        )
      } finally {
        setLoading(false)
      }
    }

    loadDashboard()
  }, [])

  // Chronomètre : actualisation toutes les secondes pendant l'import
  useEffect(() => {
    if (!isImporting) {
      return
    }

    const intervalId = setInterval(() => {
      setCurrentTime(Date.now())
    }, 1000)

    return () => clearInterval(intervalId)
  }, [isImporting])

  // Lancer une synchronisation
  const handleStartImport = async () => {
    try {
      setStarting(true)
      setSyncError(null)

      const response = await startImport()

      setCurrentTime(Date.now())
      setImportId(response.import_id)
      setImportProgress(null)
      setIsImporting(true)

    } catch (err) {
      console.error(err)
      setSyncError(
        'Impossible de lancer la synchronisation.'
      )
    } finally {
      setStarting(false)
    }
  }

  // Suivi automatique de la synchronisation
  useEffect(() => {
    if (!isImporting || importId === null) {
      return
    }

    let cancelled = false
    let timeoutId: ReturnType<typeof setTimeout>

    const pollImportStatus = async () => {
      if (cancelled) return

      try {
        const response = await getImportStatus()

        const currentImport = response.last_import

        // Vérifier qu'il s'agit bien de notre synchronisation
        if (!currentImport || currentImport.id !== importId) {
          timeoutId = setTimeout(pollImportStatus, 2000)
          return
        }

        setImportProgress(currentImport)
        setSyncError(null)

        // Synchronisation terminée
        if (currentImport.status !== 'running') {
          setIsImporting(false)

          // Actualiser automatiquement les indicateurs
          try {
            await refreshDashboard()
          } catch (err) {
            console.error(err)
            setSyncError(
              'Synchronisation terminée, mais impossible d actualiser les indicateurs.'
            )
          }

          return
        }

      } catch (err) {
        console.error(err)
        setSyncError(
          'Erreur lors de la récupération de la progression.'
        )
      }

      if (!cancelled) {
        timeoutId = setTimeout(pollImportStatus, 2000)
      }
    }

    pollImportStatus()

    return () => {
      cancelled = true
      clearTimeout(timeoutId)
    }
  }, [isImporting, importId, refreshDashboard])

  // Calcul des indicateurs
  const totalStations = stations.length

  const activeStations = stations.filter(
    station => station.is_active
  ).length

  const inactiveStations = totalStations - activeStations

  const formattedLastObservation = statistics?.last_observation_at
    ? new Intl.DateTimeFormat('fr-FR', {
        dateStyle: 'short',
        timeStyle: 'short'
      }).format(new Date(statistics.last_observation_at))
    : 'Non disponible'

  const indicators = [
    {
      title: 'Stations totales',
      value: totalStations.toLocaleString('fr-FR'),
      description: 'Stations enregistrées',
      color: 'text-blue-600',
      background: 'bg-blue-50',
    },
    {
      title: 'Stations actives',
      value: activeStations.toLocaleString('fr-FR'),
      description: 'Stations opérationnelles',
      color: 'text-green-600',
      background: 'bg-green-50',
    },
    {
      title: 'Stations inactives',
      value: inactiveStations.toLocaleString('fr-FR'),
      description: 'Stations non opérationnelles',
      color: 'text-gray-600',
      background: 'bg-gray-100',
    },
    {
      title: 'Observations enregistrées',
      value: statistics?.total_observations?.toLocaleString('fr-FR') ?? '-',
      description: 'Observations stockées dans PostgreSQL',
      color: 'text-purple-600',
      background: 'bg-purple-50',
    },
    {
      title: 'Observations (24h)',
      value: observationsLast24h?.observations_last_24h?.toLocaleString('fr-FR') ?? '-',
      description: 'Observations enregistrées sur les dernières 24 heures',
      color: 'text-indigo-600',
      background: 'bg-indigo-50',
    },
    {
      title: 'Dernière observation',
      value: formattedLastObservation,
      description: 'Date et heure de la dernière mesure',
      color: 'text-orange-600',
      background: 'bg-orange-50',
    },
  ]

  // Progression réelle : succès + erreurs
  const completedStations = importProgress
    ? importProgress.stations_processed +
      importProgress.failed_stations
    : 0

  const progressPercent = importProgress &&
    importProgress.total_stations > 0
      ? Math.min(
          100,
          Math.round(
            (completedStations / importProgress.total_stations) * 100
          )
        )
      : 0

  // Calcul de la durée de synchronisation
  const startedAt = importProgress?.started_at
    ? new Date(importProgress.started_at).getTime()
    : null

  const finishedAt = importProgress?.finished_at
    ? new Date(importProgress.finished_at).getTime()
    : null

  const elapsedSeconds = startedAt !== null && !isNaN(startedAt)
    ? Math.max(
        0,
        Math.floor(
          ((finishedAt ?? currentTime) - startedAt) / 1000
        )
      )
    : null

  const formattedDuration = elapsedSeconds !== null
    ? formatDuration(elapsedSeconds)
    : null

  const statusLabels: Record<string, string> = {
    running: 'Synchronisation en cours',
    success: 'Synchronisation terminée avec succès',
    partial: 'Synchronisation terminée avec des erreurs',
    failed: 'Synchronisation échouée'
  }

  const statusColors: Record<string, string> = {
    running: 'bg-blue-100 text-blue-700',
    success: 'bg-green-100 text-green-700',
    partial: 'bg-orange-100 text-orange-700',
    failed: 'bg-red-100 text-red-700'
  }

  return (
    <div className="space-y-6">

      {/* En-tête */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Tableau de bord
        </h1>

        <p className="mt-1 text-sm text-gray-500">
          Vue d'ensemble du réseau hydrométrique HydroMonitor.
        </p>
      </div>

      {/* Synchronisation */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">

        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">

          <div>
            <h2 className="text-lg font-semibold text-gray-900">
              Synchronisation Hub'Eau
            </h2>

            <p className="mt-1 text-sm text-gray-500">
              Actualiser les observations hydrométriques de toutes les stations.
            </p>
          </div>

          <button
            onClick={handleStartImport}
            disabled={starting || isImporting}
            className="inline-flex items-center justify-center rounded-lg bg-blue-600 px-5 py-3 font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {starting
              ? 'Lancement...'
              : isImporting
                ? 'Synchronisation en cours...'
                : 'Lancer la synchronisation'}
          </button>

        </div>

        {/* Erreur */}
        {syncError && (
          <div className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {syncError}
          </div>
        )}

        {/* Progression */}
        {importProgress && (
          <div className="mt-6 space-y-4">

            <div className="flex flex-wrap items-center justify-between gap-2">

              <div className="flex flex-wrap items-center gap-3">
                <span className="font-medium text-gray-800">
                  {importProgress.status === 'running'
                    ? "Progression de l'import"
                    : "Import terminé en :"}
                </span>

                {formattedDuration !== null && (
                  <span className="inline-flex items-center gap-1.5 rounded-md bg-gray-100 px-2.5 py-1 text-sm font-semibold text-gray-700">
                    <span aria-hidden="true">⏱</span>
                    {formattedDuration}
                  </span>
                )}
              </div>

              <span className={`rounded-full px-3 py-1 text-xs font-medium ${
                statusColors[importProgress.status] ??
                'bg-gray-100 text-gray-700'
              }`}>
                {statusLabels[importProgress.status] ??
                  importProgress.status}
              </span>

            </div>

            {/* Barre de progression */}
            <div className="h-3 w-full overflow-hidden rounded-full bg-gray-200">

              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  importProgress.status === 'failed'
                    ? 'bg-red-500'
                    : importProgress.status === 'partial'
                      ? 'bg-orange-500'
                      : 'bg-blue-600'
                }`}
                style={{ width: `${progressPercent}%` }}
              />

            </div>

            <div className="flex justify-between text-sm text-gray-600">
              <span>
                {completedStations} / {importProgress.total_stations} stations terminées
              </span>

              <span className="font-semibold">
                {progressPercent} %
              </span>
            </div>

            {/* Bilan de l'import */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">

              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-xs text-gray-500">
                  Observations reçues
                </p>
                <p className="mt-1 text-xl font-bold text-gray-900">
                  {importProgress.total_received.toLocaleString('fr-FR')}
                </p>
              </div>

              <div className="rounded-lg bg-green-50 p-3">
                <p className="text-xs text-gray-500">
                  Insérées
                </p>
                <p className="mt-1 text-xl font-bold text-green-700">
                  {importProgress.inserted.toLocaleString('fr-FR')}
                </p>
              </div>

              <div className="rounded-lg bg-blue-50 p-3">
                <p className="text-xs text-gray-500">
                  Actualisées
                </p>
                <p className="mt-1 text-xl font-bold text-blue-700">
                  {importProgress.updated.toLocaleString('fr-FR')}
                </p>
              </div>

              <div className="rounded-lg bg-gray-100 p-3">
                <p className="text-xs text-gray-500">
                  Inchangées
                </p>
                <p className="mt-1 text-xl font-bold text-gray-700">
                  {importProgress.unchanged.toLocaleString('fr-FR')}
                </p>
              </div>

            </div>

            {importProgress.failed_stations > 0 && (
              <p className="text-sm text-orange-700">
                {importProgress.failed_stations} station(s) en erreur.
              </p>
            )}

            {importProgress.error_message && (
              <details className="rounded-lg bg-red-50 p-3">
                <summary className="cursor-pointer text-sm font-medium text-red-700">
                  Consulter les erreurs de synchronisation
                </summary>

                <pre className="mt-3 whitespace-pre-wrap text-xs text-red-700">
                  {importProgress.error_message}
                </pre>
              </details>
            )}

            {importProgress.finished_at && (
              <p className="text-xs text-gray-500">
                Terminé le{' '}
                {new Intl.DateTimeFormat('fr-FR', {
                  dateStyle: 'short',
                  timeStyle: 'short'
                }).format(new Date(importProgress.finished_at))}
              </p>
            )}

          </div>
        )}

      </div>

      {/* Indicateurs */}
      {loading ? (
        <p className="text-gray-500">
          Chargement des indicateurs...
        </p>
      ) : error ? (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-700">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">

          {indicators.map(indicator => (
            <div
              key={indicator.title}
              className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
            >

              <div className={`inline-flex rounded-lg p-3 ${indicator.background}`}>
                <span className={`text-2xl font-bold ${indicator.color}`}>
                  {indicator.value}
                </span>
              </div>

              <h2 className="mt-4 font-semibold text-gray-900">
                {indicator.title}
              </h2>

              <p className="mt-1 text-sm text-gray-500">
                {indicator.description}
              </p>

            </div>
          ))}

        </div>
      )}

    </div>
  )
}

export default Dashboard
