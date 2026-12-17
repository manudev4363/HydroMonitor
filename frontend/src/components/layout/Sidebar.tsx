import { NavLink } from 'react-router'
import {
  LayoutDashboard,
  Map,
  Waves,
  Activity,
  MonitorCheck,
} from 'lucide-react'

interface SidebarProps {
  isOpen: boolean
  onClose: () => void
}

const navItems = [
  {
    to: '/',
    label: 'Tableau de bord',
    icon: LayoutDashboard,
    end: true,
  },
  {
    to: '/map',
    label: 'Carte interactive',
    icon: Map,
  },
  {
    to: '/stations',
    label: 'Stations',
    icon: Waves,
  },
  {
    to: '/observations',
    label: 'Observations',
    icon: Activity,
  },
  {
    to: '/monitoring',
    label: 'Monitoring',
    icon: MonitorCheck,
  },
]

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
        {navItems.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onClose}
            className={({ isActive }) =>
              `flex items-center gap-3 p-3 rounded-lg transition-colors ${
                isActive
                  ? 'bg-blue-600 text-white'
                  : 'text-slate-300 hover:bg-slate-700 hover:text-white'
              }`
            }
          >
            <Icon size={20} strokeWidth={1.8} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}

export default Sidebar