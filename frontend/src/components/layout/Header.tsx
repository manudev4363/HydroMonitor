
function Header() {
  return (
    <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-8">
      <h2 className="text-lg font-semibold text-slate-800">
        Supervision hydrométrique en Haute-Loire
      </h2>

      <div className="flex items-center gap-3">
        <img
          src="/logo-hydromonitor-43.png"
          alt="Logo HydroMonitor 43"
          className="h-24 w-24 object-contain"
        />
      </div>
    </header>
  )
}

export default Header
