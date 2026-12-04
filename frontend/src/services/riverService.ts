
import type { FeatureCollection, Geometry } from 'geojson'

const WFS_URL = 'https://data.geopf.fr/wfs/ows'

export interface RiverProperties {
  toponyme?: string | null
  code_hydrographique?: string | null
  caractere_permanent?: string | null
  importance?: number | null
}

export type RiverFeature = {
  type: 'Feature'
  geometry: Geometry
  properties: RiverProperties
  id?: string | number
}

export type RiverCollection = FeatureCollection<
  Geometry,
  RiverProperties
>

export async function getRivers(
  bounds: {
    west: number
    south: number
    east: number
    north: number
  },
  signal?: AbortSignal,
): Promise<RiverCollection> {
  const params = new URLSearchParams({
    SERVICE: 'WFS',
    VERSION: '2.0.0',
    REQUEST: 'GetFeature',
    TYPENAMES: 'BDTOPO_V3:cours_d_eau',
    SRSNAME: 'CRS:84',
    BBOX: `${bounds.west},${bounds.south},${bounds.east},${bounds.north},CRS:84`,
    COUNT: '1000',
    OUTPUTFORMAT: 'application/json',
  })

  const response = await fetch(`${WFS_URL}?${params}`, { signal })

  if (!response.ok) {
    throw new Error(`Erreur IGN WFS : ${response.status}`)
  }

  return response.json() as Promise<RiverCollection>
}
