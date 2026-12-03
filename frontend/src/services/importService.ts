
import api from './api'

export type ImportStatus = 'running' | 'success' | 'partial' | 'failed'

export interface ImportProgress {
  id: number
  started_at: string
  finished_at: string | null
  status: ImportStatus
  stations_processed: number
  total_stations: number
  failed_stations: number
  total_received: number
  inserted: number
  updated: number
  unchanged: number
  error_message: string | null
}

export interface ImportStatusResponse {
  last_import: ImportProgress | null
  message?: string
}

export interface StartImportResponse {
  import_id: number
  status: ImportStatus
  message: string
}

export async function startImport(): Promise<StartImportResponse> {
  const response = await api.post<StartImportResponse>(
    '/stations/observations/import-all'
  )

  return response.data
}

export async function getImportStatus(): Promise<ImportStatusResponse> {
  const response = await api.get<ImportStatusResponse>(
    '/stations/observations/import-status'
  )

  return response.data
}
