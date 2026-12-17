import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router'

import MainLayout from './components/layout/MainLayout'

// Chargement différé des pages
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Stations = lazy(() => import('./pages/Stations'))
const StationDetail = lazy(() => import('./pages/StationDetail'))
const Observations = lazy(() => import('./pages/Observations'))
const MapHL = lazy(() => import('./pages/Map'))
const Monitoring = lazy(() => import('./pages/Monitoring'))

function App() {
  return (
    <BrowserRouter>
      <Suspense
        fallback={
          <div className="flex min-h-screen items-center justify-center">
            <p className="text-slate-500">
              Chargement de HydroMonitor...
            </p>
          </div>
        }
      >
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/stations" element={<Stations />} />
            <Route path="/map" element={<MapHL />} />
            <Route
              path="/stations/:code"
              element={<StationDetail />}
            />
            <Route
              path="/observations"
              element={<Observations />}
            />
            <Route
              path="/monitoring"
              element={<Monitoring />}
            />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}

export default App