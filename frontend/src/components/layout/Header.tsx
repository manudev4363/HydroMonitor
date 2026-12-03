interface HeaderProps {
  onMenuClick: () => void
}

function Header({ onMenuClick }: HeaderProps) {
  return (
    <header className="min-h-16 bg-white border-b border-slate-200 flex items-center justify-between px-4 md:px-8 py-2">

      <div className="flex items-center gap-3 min-w-0">

        {/* Bouton hamburger : uniquement sur mobile */}
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Ouvrir le menu"
          className="md:hidden p-2 rounded-lg text-slate-700 hover:bg-slate-100"
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="24"
            height="24"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="4" y1="6" x2="20" y2="6" />
            <line x1="4" y1="12" x2="20" y2="12" />
            <line x1="4" y1="18" x2="20" y2="18" />
          </svg>
        </button>

        <h2 className="text-sm sm:text-base md:text-lg font-semibold text-slate-800 truncate">
          <span className="hidden sm:inline">
            Supervision hydrométrique en Haute-Loire
          </span>

          <span className="sm:hidden">
            HydroMonitor 43
          </span>
        </h2>
      </div>

      <div className="flex items-center shrink-0">
        <img
          src="/logo-hydromonitor-43.png"
          alt="Logo HydroMonitor 43"
          className="h-12 w-12 md:h-16 md:w-16 object-contain"
        />
      </div>

    </header>
  )
}

export default Header