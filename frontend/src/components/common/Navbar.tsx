import { Link, useLocation } from 'react-router-dom';

const links = [
  { to: '/', label: 'New Run' },
  { to: '/history', label: 'History' },
  { to: '/compare', label: 'Compare' },
  { to: '/experiment', label: 'Experiment' },
];

export function Navbar() {
  const location = useLocation();

  return (
    <nav className="border-b border-[#1e2430] bg-[#0d1017] sticky top-0 z-50">
      <div className="max-w-[1440px] mx-auto px-4 flex items-center h-12">
        <Link to="/" className="flex items-center gap-2 mr-8">
          <div className="w-2 h-2 rounded-full bg-emerald-400" />
          <span className="text-sm font-semibold text-white tracking-tight">
            Adaptive Execution Agent
          </span>
        </Link>
        <div className="flex gap-0.5">
          {links.map(link => {
            const active = location.pathname === link.to ||
              (link.to !== '/' && location.pathname.startsWith(link.to));
            return (
              <Link
                key={link.to}
                to={link.to}
                className={`px-3 py-1.5 text-xs font-medium rounded transition-colors ${
                  active
                    ? 'bg-[#1e2430] text-white'
                    : 'text-gray-500 hover:text-gray-300'
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
