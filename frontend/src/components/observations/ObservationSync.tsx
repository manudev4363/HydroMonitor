
import { useCallback, useEffect, useState } from "react";
import axios from "axios";
import api from "../../services/api";

interface ImportStatus {
  id: number;
  started_at: string;
  finished_at: string | null;
  status: "running" | "success" | "partial" | "failed";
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

function ObservationSync() {
  const [lastImport, setLastImport] = useState<ImportStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [starting, setStarting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const isRunning = lastImport?.status === "running";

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

useEffect(() => {
let cancelled = false;

const loadStatus = async () => {
    try {
    const response = await api.get<ImportStatusResponse>(
        "/stations/observations/import-status"
    );

    if (!cancelled) {
        setLastImport(response.data.last_import);
        setError(null);
    }
    } catch {
    if (!cancelled) {
        setError(
        "Impossible de récupérer le statut de synchronisation."
        );
    }
    } finally {
    if (!cancelled) {
        setLoading(false);
    }
    }
};

  void loadStatus();

  return () => {
    cancelled = true;
  };
}, []);

  // Actualisation automatique toutes les 3 secondes.
  useEffect(() => {
    if (!isRunning) return;

    const interval = window.setInterval(() => {
      void fetchStatus();
    }, 3000);

    return () => window.clearInterval(interval);
  }, [isRunning, fetchStatus]);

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

  const progress =
    lastImport && lastImport.total_stations > 0
      ? Math.round(
          (lastImport.stations_processed /
            lastImport.total_stations) * 100
        )
      : 0;

  const statusLabels: Record<ImportStatus["status"], string> = {
    running: "Synchronisation en cours",
    success: "Synchronisation terminée",
    partial: "Synchronisation partielle",
    failed: "Synchronisation échouée",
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

      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">
            Synchronisation des données
          </h2>

          <p className="text-sm text-gray-500 mt-1">
            Mise à jour des observations depuis Hub'Eau.
          </p>
        </div>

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
      </div>

      {error && (
        <div className="bg-red-50 text-red-700 p-3 rounded-lg text-sm">
          {error}
        </div>
      )}

      {lastImport && (
        <div className="space-y-4">

          <div className="flex justify-between items-center">
            <span className="text-sm font-medium text-gray-700">
              {statusLabels[lastImport.status]}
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
