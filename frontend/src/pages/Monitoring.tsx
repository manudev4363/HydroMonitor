import ServiceStatus from '../components/monitoring/ServiceStatus'

function Monitoring() {
  return (
    <div className="space-y-6">

      <div>
        <h1 className="text-2xl font-bold text-gray-900">
          Monitoring
        </h1>

        <p className="mt-1 text-sm text-gray-500">
          Supervision technique des services et infrastructures
          utilisés par HydroMonitor 43.
        </p>
      </div>

      <ServiceStatus />

    </div>
  )
}

export default Monitoring