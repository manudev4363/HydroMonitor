
import { useCallback, useEffect, useState } from "react";
import axios from "axios";
import api from "../../services/api";
import { stopObservationImport } from "../../services/observationService";

interface ImportStatus {
  id: number;
  started_at: string;
  finished_at: string | null;
  status:
    | "running"
    | "stopping"
    | "stopped"
    | "success"
    | "partial"
    | "failed";
  stations_processed: number;
  total_stations: number;
  failed_stations: number;
  total_received: number;
  inserted: number;
  updated: number;
  unchanged: number;
  error_message: string | null;
}

interface ImportStatusResponse {
  last_import: ImportStatus | null;
  message?: string;
}

function formatDuration(milliseconds: number): string {
  const totalSeconds = Math.max(0, Math.floor(milliseconds / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    const remainingMinutes = minutes % 60;

    return `${hours} h ${remainingMinutes} min ${seconds} s`;
  }

  return `${minutes} min ${seconds.toString().padStart(2, "0")} s`;
}

function ObservationSync() {
  const [lastImport, setLastImport] = useState<ImportStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [starting, setStarting] = useState<boolean>(false);
  const [stopping, setStopping] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState<number | null>(null);

  const isRunning =
    lastImport?.status === "running" ||
    lastImport?.status === "stopping";

  const fetchStatus = useCallback(async (): Promise<void> => {
    try {
      const response = await api.get<ImportStatusResponse>(
        "/stations/observations/import-status"
      );

      setLastImport(response.data.last_import);
      setError(null);
    } catch {
      setError(
        "Impossible de récupérer le statut de synchronisation."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  // Chargement initial du statut.
  useEffect(() => {
    const timeout = window.setTimeout(() => {
      void fetchStatus();
    }, 0);

    return () => window.clearTimeout(timeout);
  }, [fetchStatus]);

  // Actualisation du statut toutes les 3 secondes.
  useEffect(() => {
    if (!isRunning) return;

    const interval = window.setInterval(() => {
      void fetchStatus();
    }, 3000);

    return () => window.clearInterval(interval);
  }, [isRunning, fetchStatus]);

  // Chronomètre actualisé chaque seconde.
  useEffect(() => {
    if (!isRunning) return;

    const interval = window.setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => window.clearInterval(interval);
  }, [isRunning]);

  const startImport = async (): Promise<void> => {
    setStarting(true);
    setError(null);

    try {
      await api.post("/stations/observations/import-all");

      await fetchStatus();
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const message =
          err.response?.data?.detail ||
          "Impossible de lancer la synchronisation.";

        setError(
          typeof message === "string"
            ? message
            : "Impossible de lancer la synchronisation."
        );
      } else {
        setError("Une erreur inattendue est survenue.");
      }
    } finally {
      setStarting(false);
    }
  };

  const stopImport = async (): Promise<void> => {
    if (!lastImport || lastImport.status !== "running") return;

    setStopping(true);
    setError(null);

    try {
      await stopObservationImport(lastImport.id);

      await fetchStatus();
    } catch (err: unknown) {
      if (axios.isAxiosError(err)) {
        const message =
          err.response?.data?.detail ||
          "Impossible d'arrêter la synchronisation.";

        setError(
          typeof message === "string"
            ? message
            : "Impossible d'arrêter la synchronisation."
        );
      } else {
        setError("Une erreur inattendue est survenue.");
      }
    } finally {
      setStopping(false);
    }
  };

  const progress =
    lastImport && lastImport.total_stations > 0
      ? Math.round(
          (lastImport.stations_processed /
            lastImport.total_stations) * 100
        )
      : 0;

  // Calcul de la durée réelle de l'import.
  const duration = lastImport
    ? new Date(
        lastImport.finished_at ??
          (isRunning
            ? new Date(
                now ?? new Date(lastImport.started_at).getTime()
              ).toISOString()
            : lastImport.started_at)
      ).getTime() -
      new Date(lastImport.started_at).getTime()
    : 0;

  const formattedDuration = formatDuration(duration);

  const statusLabels: Record<ImportStatus["status"], string> = {
    running: "Import des données en cours",
    stopping: "Arrêt de la synchronisation...",
    stopped: "Synchronisation arrêtée",
    success: "Import terminé avec succès",
    partial: "Import terminé avec des erreurs",
    failed: "Import échoué",
  };

  if (loading) {
    return (
      <div className="text-sm text-gray-500">
        Chargement du statut...
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6 space-y-5">

      {/* En-tête et boutons */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">
            Synchronisation des données
          </h2>

          <p className="text-sm text-gray-500 mt-1">
            Mise à jour des observations depuis Hub'Eau.
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-2">

          <button
            onClick={startImport}
            disabled={isRunning || starting}
            className="px-4 py-2 rounded-lg text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
          >
            {starting
              ? "Lancement..."
              : isRunning
                ? "Synchronisation en cours..."
                : "Synchroniser les données"}
          </button>

          {isRunning && (
            <button
              onClick={stopImport}
              disabled={
                stopping ||
                lastImport?.status === "stopping"
              }
              className="px-4 py-2 rounded-lg text-sm font-medium text-white bg-red-600 hover:bg-red-700 disabled:bg-gray-400 disabled:cursor-not-allowed"
            >
              {stopping || lastImport?.status === "stopping"
                ? "Arrêt demandé..."
                : "Arrêter la synchronisation"}
            </button>
          )}

        </div>
      </div>

      {/* Erreurs */}
      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-lg text-sm">
          {error}
        </div>
      )}

      {lastImport && (
        <div className="space-y-4">

          {/* Statut et durée */}
          <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2">

            <div className="flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  lastImport.status === "running"
                    ? "bg-blue-500 animate-pulse"
                    : lastImport.status === "stopping"
                      ? "bg-orange-500 animate-pulse"
                      : lastImport.status === "success"
                        ? "bg-green-500"
                        : lastImport.status === "stopped"
                          ? "bg-gray-500"
                          : lastImport.status === "partial"
                            ? "bg-orange-500"
                            : "bg-red-500"
                }`}
              />

              <span className="text-sm font-semibold text-gray-800">
                {statusLabels[lastImport.status]}
              </span>
            </div>

            <div
              className={`text-sm font-semibold ${
                isRunning
                  ? lastImport.status === "stopping"
                    ? "text-orange-600"
                    : "text-blue-600"
                  : lastImport.status === "success"
                    ? "text-green-600"
                    : "text-gray-700"
              }`}
            >
              {isRunning
                ? `Durée : ${formattedDuration}`
                : `Durée totale : ${formattedDuration}`}
            </div>

          </div>

          {/* Barre de progression */}
          <div>
            <div className="flex justify-between items-center mb-2">
              <span className="text-sm font-medium text-gray-700">
                Progression
              </span>

              <span className="text-sm font-semibold text-gray-900">
                {progress} %
              </span>
            </div>

            <div className="w-full bg-gray-200 rounded-full h-2.5">
              <div
                className="bg-blue-600 h-2.5 rounded-full transition-all duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>

          {/* Statistiques */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">

            <div>
              <p className="text-xs text-gray-500">
                Stations traitées
              </p>
              <p className="text-xl font-semibold text-gray-900">
                {lastImport.stations_processed} / {lastImport.total_stations}
              </p>
            </div>

            <div>
              <p className="text-xs text-gray-500">
                Observations reçues
              </p>
              <p className="text-xl font-semibold text-gray-900">
                {lastImport.total_received.toLocaleString("fr-FR")}
              </p>
            </div>

            <div>
              <p className="text-xs text-gray-500">
                Insérées
              </p>
              <p className="text-xl font-semibold text-green-600">
                {lastImport.inserted.toLocaleString("fr-FR")}
              </p>
            </div>

            <div>
              <p className="text-xs text-gray-500">
                Mises à jour
              </p>
              <p className="text-xl font-semibold text-blue-600">
                {lastImport.updated.toLocaleString("fr-FR")}
              </p>
            </div>

          </div>

          <div className="text-sm text-gray-500">
            Observations inchangées :{" "}
            {lastImport.unchanged.toLocaleString("fr-FR")}

            {" · "}

            Stations en erreur : {lastImport.failed_stations}
          </div>

          {/* Détails des erreurs */}
          {lastImport.error_message && (
            <details className="bg-red-50 rounded-lg p-3 text-sm text-red-700">
              <summary className="cursor-pointer font-medium">
                Consulter les erreurs
              </summary>

              <pre className="mt-2 whitespace-pre-wrap text-xs">
                {lastImport.error_message}
              </pre>
            </details>
          )}

        </div>
      )}

      {!lastImport && (
        <p className="text-sm text-gray-500">
          Aucune synchronisation enregistrée.
        </p>
      )}

    </div>
  );
}

export default ObservationSync;
