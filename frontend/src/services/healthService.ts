
import api from './api'

export interface ServiceHealth {
  service: string
  status: 'available' | 'unavailable'
  response_time_ms: number | null
}

export async function getHubeauHealth(): Promise<ServiceHealth> {
  const response = await api.get<ServiceHealth>('/health/hubeau')

  return response.data
}

export async function getDatabaseHealth(): Promise<ServiceHealth> {
  const response = await api.get<ServiceHealth>('/health/database')

  return response.data
}
