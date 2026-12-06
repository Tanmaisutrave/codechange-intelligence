import { ChevronRight } from 'lucide-react';
import { Link } from 'react-router-dom';
import { APP_ROUTE_META } from '../../data/appShellData';

interface BreadcrumbsProps {
  pathname: string;
}

export function Breadcrumbs({ pathname }: BreadcrumbsProps) {
  const normalizedPath =
    pathname.endsWith('/') && pathname.length > 1
      ? pathname.slice(0, -1)
      : pathname;

  const meta = APP_ROUTE_META[normalizedPath] ?? APP_ROUTE_META['/app'];
  const isOverview = meta.path === '/app';

  return (
    <nav aria-label="Breadcrumb" className="flex items-center gap-2 min-w-0">
      <Link
        to="/app"
        className="font-[var(--font-mono-label)] text-[11px] tracking-[0.14em] text-[#77766F] uppercase transition-colors hover:text-[#C65E3D]"
      >
        Workspace
      </Link>
      <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[#77766F]" aria-hidden="true" />
      <span
        className={`truncate font-[var(--font-mono-label)] text-[11px] tracking-[0.12em] uppercase ${
          isOverview ? 'text-[#C65E3D]' : 'text-[#191A17]'
        }`}
        aria-current="page"
      >
        {meta.breadcrumb}
      </span>
    </nav>
  );
}
