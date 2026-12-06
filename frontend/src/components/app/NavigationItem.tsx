import type { LucideIcon } from 'lucide-react';
import { NavLink } from 'react-router-dom';

interface NavigationItemProps {
  to: string;
  label: string;
  icon: LucideIcon;
  collapsed?: boolean;
  end?: boolean;
  onNavigate?: () => void;
}

export function NavigationItem({
  to,
  label,
  icon: Icon,
  collapsed = false,
  end = false,
  onNavigate,
}: NavigationItemProps) {
  return (
    <NavLink
      to={to}
      end={end}
      onClick={onNavigate}
      title={collapsed ? label : undefined}
      className={({ isActive }) =>
        `group relative flex items-center gap-3 rounded-[2px] px-3 py-2.5 text-[13.5px] font-medium transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#C65E3D] ${
          collapsed ? 'justify-center px-2' : ''
        } ${
          isActive
            ? 'bg-[#252621] text-[#F3F1E8]'
            : 'text-[#A8A69E] hover:bg-[#22231E] hover:text-[#F3F1E8]'
        }`
      }
    >
      {({ isActive }) => (
        <>
          <span
            aria-hidden="true"
            className={`absolute top-1.5 bottom-1.5 left-0 w-[2px] transition-opacity duration-150 ${
              isActive
                ? 'bg-[#C65E3D] opacity-100'
                : 'bg-[#C65E3D]/60 opacity-0 group-hover:opacity-60'
            }`}
          />
          <Icon
            className={`h-4 w-4 shrink-0 transition-colors duration-150 ${
              isActive
                ? 'text-[#C65E3D]'
                : 'text-[#77766F] group-hover:text-[#D8D4C8]'
            }`}
            strokeWidth={1.75}
          />
          {!collapsed && <span className="truncate">{label}</span>}
        </>
      )}
    </NavLink>
  );
}
