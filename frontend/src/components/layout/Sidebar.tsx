import { NavLink } from 'react-router'

interface SidebarProps {
  isOpen: boolean
  onClose: () => void
}

function Sidebar({ isOpen, onClose }: SidebarProps) {
  return (
    <aside
      className={`
        fixed inset-y-0 left-0 z-50
        w-64 min-h-screen
        bg-slate-900 text-white p-6
        transition-transform duration-300 ease-in-out
        md:static md:z-auto md:translate-x-0
        ${isOpen ? 'translate-x-0' : '-translate-x-full'}
      `}
    >
      <h1 className="text-2xl font-bold mb-10">
        HydroMonitor
      </h1>

      <nav className="flex flex-col gap-3">
        <NavLink
          to="/"
          end
          onClick={onClose}
          className={({ isActive }) =>
            `p-3 rounded-lg transition-colors ${
              isActive
                ? 'bg-blue-600'
                : 'hover:bg-slate-700'
            }`
          }
        >
          Tableau de bord
        </NavLink>

        <NavLink
          to="/map"
          onClick={onClose}
          className={({ isActive }) =>
            `p-3 rounded-lg transition-colors ${
              isActive
                ? 'bg-blue-600'
                : 'hover:bg-slate-700'
            }`
          }
        >
          Carte intéractive
        </NavLink>

        <NavLink
          to="/stations"
          onClick={onClose}
          className={({ isActive }) =>
            `p-3 rounded-lg transition-colors ${
              isActive
                ? 'bg-blue-600'
                : 'hover:bg-slate-700'
            }`
          }
        >
          Stations
        </NavLink>

        <NavLink
          to="/observations"
          onClick={onClose}
          className={({ isActive }) =>
            `p-3 rounded-lg transition-colors ${
              isActive
                ? 'bg-blue-600'
                : 'hover:bg-slate-700'
            }`
          }
        >
          Observations
        </NavLink>
      </nav>
    </aside>
  )
}

export default Sidebar