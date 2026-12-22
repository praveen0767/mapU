'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  ChevronDown,
  ChevronRight,
  ClipboardList,
  Command,
  Database,
  FileQuestion,
  FileSpreadsheet,
  FolderKanban,
  Globe,
  Home,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { apiRequest } from '../api/client';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale, type TranslationKey } from '../i18n';
import type { Booth, Constituency, DataSourceStatusResponse, ReadinessResponse, RoleCode } from '../types';
import { GappaCharacter } from './gappa/GappaCharacter';
import { useGappa } from './gappa/GappaContext';
import { GappaDrawer } from './gappa/GappaDrawer';
import { PasswordChangeGate } from './PasswordChangeGate';

interface NavItem {
  to: string;
  labelKey?: TranslationKey;
  fallbackLabel?: string;
  groupKey: TranslationKey;
  icon: React.ComponentType<{ className?: string }>;
  end?: boolean;
  isGappa?: boolean;
}

const SIDEBAR_STORAGE_KEY = 'mapu_sidebar_collapsed';

function getNavItems(roles: RoleCode[]): NavItem[] {
  const items: NavItem[] = [];
  const isAdmin = roles.includes('ADMIN');
  const isResearcher = roles.includes('RESEARCHER');
  const isCoordinator = roles.includes('COORDINATOR');
  const isAuditor = roles.includes('AUDITOR');
  const isFieldWorker = roles.includes('FIELD_WORKER');

  if (isAdmin || isResearcher || isAuditor) {
    items.push({
      to: '/command-centre',
      labelKey: 'nav.commandCentre',
      groupKey: 'shell.groupWorkspace',
      icon: LayoutDashboard,
    });
  }
  if (isAdmin || isResearcher) {
    items.push({
      to: '/gappa',
      fallbackLabel: 'GAPPA Intelligence',
      groupKey: 'shell.groupWorkspace',
      icon: Sparkles,
      isGappa: true,
    });
  }
  if (isAdmin || isResearcher) {
    items.push({
      to: '/geospatial',
      labelKey: 'nav.geospatial',
      groupKey: 'shell.groupExplore',
      icon: MapPin,
    });
    items.push({
      to: '/booths',
      labelKey: 'nav.boothRegistry',
      groupKey: 'shell.groupExplore',
      icon: ClipboardList,
    });
    items.push({
      to: '/intelligence',
      labelKey: 'nav.intelligence',
      groupKey: 'shell.groupExplore',
      icon: BarChart3,
    });
    items.push({
      to: '/cadres',
      labelKey: 'nav.cadreDirectory',
      groupKey: 'shell.groupExplore',
      icon: Users,
    });
  }
  if (isResearcher || isAdmin) {
    items.push({
      to: '/researcher/questionnaires',
      labelKey: 'nav.questionnaires',
      groupKey: 'shell.groupOperations',
      icon: FileQuestion,
    });
    items.push({
      to: '/researcher/summaries',
      fallbackLabel: 'Research Summaries',
      groupKey: 'shell.groupInformation',
      icon: BookOpen,
    });
  }
  if (isCoordinator || isAdmin) {
    items.push({
      to: '/admin/assignments-planner',
      fallbackLabel: 'Assignment Planner',
      groupKey: 'shell.groupOperations',
      icon: ClipboardList,
    });
    items.push({
      to: '/coordinator',
      labelKey: 'nav.assignments',
      groupKey: 'shell.groupOperations',
      icon: FolderKanban,
    });
  }
  if (isAdmin || isCoordinator || isAuditor) {
    items.push({
      to: '/admin/operations',
      labelKey: 'nav.surveyOperations',
      groupKey: 'shell.groupOperations',
      icon: Activity,
      end: true,
    });
    items.push({
      to: '/admin/operations/booths',
      labelKey: 'nav.boothOperations',
      groupKey: 'shell.groupOperations',
      icon: MapPin,
    });
  }
  if (isFieldWorker) {
    items.push({
      to: '/field',
      labelKey: 'nav.myAssignments',
      groupKey: 'shell.groupOperations',
      icon: Home,
      end: true,
    });
    items.push({
      to: '/field/submissions',
      labelKey: 'nav.mySubmissions',
      groupKey: 'shell.groupOperations',
      icon: ClipboardList,
    });
  }
  if (isResearcher || isAdmin || isAuditor) {
    items.push({
      to: '/data-hub',
      labelKey: 'nav.dataHub',
      groupKey: 'shell.groupInformation',
      icon: Database,
    });
  }
  if (isResearcher || isAdmin || isCoordinator || isAuditor) {
    items.push({
      to: '/knowledge',
      labelKey: 'nav.knowledge',
      groupKey: 'shell.groupInformation',
      icon: BookOpen,
    });
  }
  if (isAdmin || isResearcher) {
    items.push({
      to: '/reports',
      labelKey: 'nav.reports',
      groupKey: 'shell.groupAnalysis',
      icon: FileSpreadsheet,
    });
  }
  if (isAdmin) {
    items.push({
      to: '/admin',
      labelKey: 'nav.admin',
      groupKey: 'shell.groupControl',
      icon: Users,
      end: true,
    });
  }
  if (isAuditor || isAdmin) {
    items.push({
      to: '/governance',
      labelKey: 'nav.governance',
      groupKey: 'shell.groupControl',
      icon: ShieldCheck,
    });
    items.push({
      to: '/auditor',
      labelKey: 'nav.audit',
      groupKey: 'shell.groupControl',
      icon: ShieldCheck,
    });
  }
  items.push({
    to: '/settings',
    labelKey: 'nav.settings',
    groupKey: 'shell.groupControl',
    icon: Settings,
  });
  return items;
}

function getInitials(name?: string | null): string {
  if (!name) return 'U';
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] || '') + (parts[1]?.[0] || parts[0]?.[1] || '')).toUpperCase();
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const { open: gappaOpen, toggle: toggleGappa, setOpen: setGappaOpen, pageContext } = useGappa();
  const router = useRouter();
  const pathname = usePathname() || '/';

  const [collapsed, setCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [commandQuery, setCommandQuery] = useState('');
  const [commandIdx, setCommandIdx] = useState(0);
  const [statusPopoverOpen, setStatusPopoverOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [readinessCheckedAt, setReadinessCheckedAt] = useState<string | null>(null);
  const [notices, setNotices] = useState<Array<{ id: string; text: string; href: string }>>([]);
  const [searchConstituencies, setSearchConstituencies] = useState<Constituency[]>([]);
  const [searchBooths, setSearchBooths] = useState<Booth[]>([]);
  const [searchLoaded, setSearchLoaded] = useState(false);

  const statusPopoverRef = useRef<HTMLDivElement | null>(null);
  const userMenuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    try {
      setCollapsed(localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true');
    } catch {
      // ignore storage errors
    }
  }, []);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(SIDEBAR_STORAGE_KEY, String(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const refreshReadiness = useCallback(() => {
    fetch('/api/ready', { credentials: 'include' })
      .then((r) => (r.ok ? (r.json() as Promise<ReadinessResponse>) : null))
      .then((data) => {
        setReadiness(data);
        setReadinessCheckedAt(new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
      })
      .catch(() => {
        setReadiness(null);
      });
  }, []);

  useEffect(() => {
    refreshReadiness();
  }, [refreshReadiness]);

  useEffect(() => {
    const onPointerDown = (e: MouseEvent) => {
      if (statusPopoverRef.current && !statusPopoverRef.current.contains(e.target as Node)) {
        setStatusPopoverOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) {
        setUserMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onPointerDown);
    return () => document.removeEventListener('mousedown', onPointerDown);
  }, []);

  useEffect(() => {
    if (
      !user ||
      !(
        user.roles.includes('ADMIN') ||
        user.roles.includes('RESEARCHER') ||
        user.roles.includes('AUDITOR')
      )
    ) {
      setNotices([]);
      return;
    }
    apiRequest<DataSourceStatusResponse>('/governance/data-sources')
      .then((ds) => {
        const items: Array<{ id: string; text: string; href: string }> = [];
        for (const d of ds.datasets) {
          for (const w of d.warnings) {
            items.push({
              id: `${d.dataset_id}:${items.length}`,
              text: `${d.name}: ${w}`,
              href: d.dataset_id === 'booth_registry' ? '/geospatial' : '/data-hub',
            });
          }
        }
        setNotices(items.slice(0, 6));
      })
      .catch(() => setNotices([]));
  }, [user]);

  useEffect(() => {
    if (!commandOpen || searchLoaded || !user) return;
    if (!(user.roles.includes('ADMIN') || user.roles.includes('RESEARCHER'))) return;
    setSearchLoaded(true);
    Promise.all([
      apiRequest<Constituency[]>('/constituencies'),
      apiRequest<Booth[]>('/booths'),
    ])
      .then(([cRes, bRes]) => {
        setSearchConstituencies(cRes);
        setSearchBooths(bRes);
      })
      .catch(() => {
        // leave empty on error
      });
  }, [commandOpen, searchLoaded, user]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCommandOpen((prev) => !prev);
        setCommandQuery('');
        setCommandIdx(0);
      } else if (e.key === 'Escape') {
        setCommandOpen(false);
        setStatusPopoverOpen(false);
        setUserMenuOpen(false);
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  useEffect(() => {
    setMobileMenuOpen(false);
    setUserMenuOpen(false);
    setStatusPopoverOpen(false);
  }, [pathname]);

  const handleLogout = async () => {
    await logout();
    router.push('/portal');
  };

  const navItems = useMemo(() => (user ? getNavItems(user.roles) : []), [user]);
  const canUseGappa = Boolean(
    user &&
      (user.roles.includes('ADMIN') || user.roles.includes('RESEARCHER')) &&
      !user.roles.includes('FIELD_WORKER')
  );
  const isGappaFullPage = pathname === '/gappa' || pathname.startsWith('/gappa/');

  const getItemLabel = useCallback(
    (item: NavItem) => (item.labelKey ? t(item.labelKey) : item.fallbackLabel || ''),
    [t]
  );

  const isNavItemActive = useCallback(
    (item: NavItem) => {
      if (item.end) return pathname === item.to;
      if (item.to === '/researcher/questionnaires' && pathname === '/researcher') return true;
      if (item.to === '/field' && pathname === '/surveyor') return true;
      if (item.to === '/field/submissions' && pathname === '/submissions') return true;
      return pathname === item.to || pathname.startsWith(`${item.to}/`);
    },
    [pathname]
  );

  const activeNavItem = useMemo(
    () => navItems.find((item) => isNavItemActive(item)) || null,
    [navItems, isNavItemActive]
  );

  const groupedNav = useMemo(() => {
    const order: TranslationKey[] = [
      'shell.groupWorkspace',
      'shell.groupExplore',
      'shell.groupOperations',
      'shell.groupInformation',
      'shell.groupAnalysis',
      'shell.groupControl',
    ];
    return order
      .map((groupKey) => ({
        groupKey,
        items: navItems.filter((item) => item.groupKey === groupKey),
      }))
      .filter((g) => g.items.length > 0);
  }, [navItems]);

  const commandActions = useMemo(() => {
    const actions: Array<{
      id: string;
      label: string;
      category: string;
      run: () => void;
    }> = [];
    for (const item of navItems) {
      actions.push({
        id: `nav:${item.to}`,
        label: getItemLabel(item),
        category: t(item.groupKey),
        run: () => router.push(item.to),
      });
    }
    for (const c of searchConstituencies) {
      actions.push({
        id: `const:${c.id}`,
        label: `${c.code} — ${c.name}`,
        category: t('common.constituency'),
        run: () => router.push('/geospatial'),
      });
    }
    for (const b of searchBooths) {
      actions.push({
        id: `booth:${b.id}`,
        label: `${b.code} · ${b.display_name}`,
        category: t('geospatial.boothDirectory'),
        run: () => router.push('/booths'),
      });
    }
    if (canUseGappa) {
      actions.push({
        id: 'action:gappa-drawer',
        label: `${t('gappa.fullTitle')} (Quick Drawer)`,
        category: 'AI Copilot',
        run: () => setGappaOpen(true),
      });
    }
    for (const opt of LOCALE_OPTIONS) {
      actions.push({
        id: `lang:${opt.code}`,
        label: `${t('app.language')}: ${opt.label}`,
        category: t('app.language'),
        run: () => setLocale(opt.code as SupportedLocale),
      });
    }
    const q = commandQuery.trim().toLowerCase();
    if (!q) return actions.filter((a) => !a.id.startsWith('booth:'));
    return actions
      .filter((a) => a.label.toLowerCase().includes(q) || a.category.toLowerCase().includes(q))
      .slice(0, 18);
  }, [
    navItems,
    getItemLabel,
    searchConstituencies,
    searchBooths,
    canUseGappa,
    commandQuery,
    router,
    setGappaOpen,
    setLocale,
    t,
  ]);

  const systemHealthy = readiness?.status === 'ready' && readiness?.database === 'ok';
  const ragOperational = Boolean(readiness?.dependencies?.qdrant?.rag_operational);

  const renderSidebarNav = (isCompact: boolean) => (
    <nav className="flex-1 px-2.5 py-3 space-y-4 overflow-y-auto" aria-label="Primary Navigation">
      {groupedNav.map((group) => (
        <div key={group.groupKey} className="space-y-0.5">
          {!isCompact ? (
            <div className="px-3 pt-1 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.09em] text-slate-400/80 select-none">
              {t(group.groupKey)}
            </div>
          ) : (
            <div className="mx-3 my-1.5 h-px bg-white/10" aria-hidden="true" />
          )}
          {group.items.map((item) => {
            const Icon = item.icon;
            const isActive = isNavItemActive(item);
            const label = getItemLabel(item);
            return (
              <Link
                key={item.to}
                href={item.to}
                title={isCompact ? label : undefined}
                aria-current={isActive ? 'page' : undefined}
                className={`group relative flex items-center h-9 ${
                  isCompact ? 'justify-center px-0' : 'gap-2.5 px-3'
                } rounded-md text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mapu-gold ${
                  isActive
                    ? 'bg-white/[0.11] text-white font-semibold'
                    : 'text-slate-300/90 hover:bg-white/[0.06] hover:text-white'
                }`}
              >
                {isActive && (
                  <span
                    className="absolute left-0 top-1.5 bottom-1.5 w-[3px] rounded-r bg-mapu-gold"
                    aria-hidden="true"
                  />
                )}
                {item.isGappa ? (
                  <GappaCharacter
                    size={20}
                    state={ragOperational ? 'idle' : 'error'}
                    decorative
                  />
                ) : (
                  <Icon
                    className={`w-[17px] h-[17px] shrink-0 transition-colors ${
                      isActive ? 'text-mapu-gold' : 'text-slate-400 group-hover:text-slate-200'
                    }`}
                  />
                )}
                {!isCompact && <span className="truncate">{label}</span>}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );

  // Compact mobile bottom quick-nav (max 4 direct routes + "More" drawer trigger, zero truncation)
  const mobileQuickLinks = useMemo(() => {
    const candidates: Array<{ to: string; shortLabel: string; icon: React.ComponentType<{ className?: string }> }> = [
      { to: '/command-centre', shortLabel: 'Home', icon: LayoutDashboard },
      { to: '/geospatial', shortLabel: 'Map', icon: MapPin },
      { to: '/booths', shortLabel: 'Booths', icon: ClipboardList },
      { to: '/admin/operations/booths', shortLabel: 'Ops', icon: Activity },
    ];
    const allowedSet = new Set(navItems.map((i) => i.to));
    const filtered = candidates.filter((c) => allowedSet.has(c.to));
    if (filtered.length > 0) return filtered.slice(0, 4);
    return navItems.slice(0, 4).map((i) => ({
      to: i.to,
      shortLabel: getItemLabel(i).split(' ')[0],
      icon: i.icon,
    }));
  }, [navItems, getItemLabel]);

  if (user?.must_change_password) {
    return <PasswordChangeGate />;
  }

  return (
    <div className="min-h-screen bg-mapu-canvas text-mapu-text flex flex-col lg:flex-row">
      {/* Desktop Institutional Collapsible Sidebar */}
      <aside
        aria-label="Workspace sidebar"
        className={`hidden lg:flex lg:flex-col lg:fixed lg:inset-y-0 z-30 bg-mapu-deep text-white border-r border-white/[0.08] transition-[width] duration-200 ${
          collapsed ? 'lg:w-[72px]' : 'lg:w-[264px]'
        }`}
      >
        {/* Brand Identity Header (proportioned circular emblem, never clipped) */}
        <div
          className={`flex items-center h-[60px] shrink-0 border-b border-white/[0.08] ${
            collapsed ? 'justify-center px-2' : 'justify-between px-3.5 gap-2'
          }`}
        >
          <Link
            href={navItems[0]?.to || '/command-centre'}
            className="flex items-center gap-2.5 min-w-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-mapu-gold rounded-md"
          >
            <div className="w-9 h-9 rounded-full bg-white p-[2px] flex items-center justify-center shrink-0 ring-1 ring-mapu-gold/40 overflow-hidden shadow-xs">
              <img
                src="/logo.png"
                alt="mapU"
                width={32}
                height={32}
                className="w-full h-full rounded-full object-cover"
              />
            </div>
            {!collapsed && (
              <div className="min-w-0">
                <div className="text-[17px] font-bold tracking-[-0.02em] text-white leading-none">
                  {t('app.title')}
                </div>
                <div className="text-[9.5px] text-mapu-gold uppercase tracking-[0.1em] font-semibold whitespace-nowrap mt-1">
                  {user?.roles.includes('ADMIN') ? 'COMPANY ADMIN PORTAL' : t('app.subtitle')}
                </div>
              </div>
            )}
          </Link>
          {!collapsed && (
            <button
              type="button"
              onClick={toggleCollapsed}
              title={t('shell.collapseSidebar')}
              aria-label={t('shell.collapseSidebar')}
              className="w-7 h-7 inline-flex items-center justify-center rounded-md text-slate-400 hover:text-white hover:bg-white/10 transition-colors shrink-0"
            >
              <PanelLeftClose className="w-4 h-4" />
            </button>
          )}
        </div>

        {renderSidebarNav(collapsed)}

        {/* Sidebar Footer: Account Identity + Collapse / Sign Out */}
        <div className="p-2.5 border-t border-white/[0.08] bg-black/15 space-y-2">
          {collapsed ? (
            <div className="flex flex-col items-center gap-1.5">
              <button
                type="button"
                onClick={toggleCollapsed}
                title={t('shell.expandSidebar')}
                aria-label={t('shell.expandSidebar')}
                className="w-9 h-9 inline-flex items-center justify-center rounded-md text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
              >
                <PanelLeftOpen className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={handleLogout}
                title={t('app.signOut')}
                aria-label={t('app.signOut')}
                className="w-9 h-9 inline-flex items-center justify-center rounded-md text-slate-300 hover:text-white hover:bg-white/10 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <>
              <div className="flex items-center gap-2.5 px-1.5 py-1">
                <div className="w-8 h-8 rounded-full bg-mapu-secondary border border-mapu-gold/35 text-mapu-gold font-mono text-[11px] font-bold flex items-center justify-center shrink-0">
                  {getInitials(user?.display_name)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-xs font-semibold text-white truncate leading-tight">
                    {user?.display_name}
                  </div>
                  <div className="flex items-center gap-1.5 mt-0.5">
                    {user?.roles.slice(0, 2).map((r) => (
                      <span
                        key={r}
                        className="inline-block px-1.5 py-[1px] text-[9.5px] font-semibold uppercase tracking-wider rounded bg-white/10 text-mapu-gold"
                      >
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="w-full h-8 flex items-center justify-center gap-2 px-3 text-xs font-medium text-slate-300 hover:text-white bg-white/[0.05] hover:bg-white/[0.11] border border-white/[0.08] rounded-md transition-colors"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>{t('app.signOut')}</span>
              </button>
            </>
          )}
        </div>
      </aside>

      {/* Tablet & Mobile Slide-Out Sidebar Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex" role="dialog" aria-modal="true" aria-label="Navigation menu">
          <div
            className="fixed inset-0 bg-mapu-deep/60 backdrop-blur-[2px]"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 w-[276px] max-w-[85vw] bg-mapu-deep text-white flex flex-col shadow-elevated survey-safe-top survey-safe-bottom">
            <div className="h-[60px] px-4 border-b border-white/10 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5 min-w-0">
                <div className="w-9 h-9 rounded-full bg-white p-[2px] flex items-center justify-center shrink-0 overflow-hidden">
                  <img
                    src="/logo.png"
                    alt="mapU"
                    width={32}
                    height={32}
                    className="w-full h-full rounded-full object-cover"
                  />
                </div>
                <div className="min-w-0">
                  <div className="text-[17px] font-bold tracking-tight text-white leading-none">
                    {t('app.title')}
                  </div>
                  <div className="text-[9.5px] text-mapu-gold uppercase tracking-[0.09em] font-semibold whitespace-nowrap mt-1">
                    {t('app.subtitle')}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label={t('common.close')}
                className="w-9 h-9 inline-flex items-center justify-center rounded-md text-slate-300 hover:bg-white/10 shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            {renderSidebarNav(false)}
            <div className="p-3.5 border-t border-white/10 space-y-2.5">
              <div className="px-1">
                <div className="text-xs font-semibold text-white truncate">{user?.display_name}</div>
                <div className="text-[11px] text-slate-400 truncate">{user?.email}</div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="w-full h-10 flex items-center justify-center gap-2 rounded-md bg-white/10 hover:bg-white/15 text-xs font-semibold"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>{t('app.signOut')}</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div
        className={`flex-1 flex flex-col min-w-0 transition-[padding] duration-200 ${
          collapsed ? 'lg:pl-[72px]' : 'lg:pl-[264px]'
        }`}
      >
        {/* Global Top Command Bar (60px height, crisp alignment, zero crushing) */}
        <header className="sticky top-0 z-20 h-[60px] bg-white/95 backdrop-blur-md border-b border-mapu-border px-3 sm:px-6 flex items-center justify-between gap-2.5">
          {/* Left: Mobile menu + Breadcrumb + Geographic Context */}
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden w-9 h-9 -ml-1 inline-flex items-center justify-center rounded-md text-mapu-navy hover:bg-mapu-canvas shrink-0"
            >
              <Menu className="w-5 h-5" />
            </button>

            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-[13px] min-w-0">
              {user?.roles.includes('ADMIN') && (
                <span className="hidden xl:inline-flex items-center px-2 py-0.5 rounded bg-mapu-navy text-mapu-gold text-[10px] font-bold uppercase tracking-wider shrink-0">
                  Company Admin
                </span>
              )}
              <span className="hidden md:inline text-mapu-muted font-medium truncate">
                {activeNavItem ? t(activeNavItem.groupKey) : t('app.title')}
              </span>
              {activeNavItem && (
                <ChevronRight className="hidden md:inline w-3.5 h-3.5 text-mapu-border-strong shrink-0" />
              )}
              <span className="font-semibold text-mapu-navy truncate">
                {activeNavItem ? getItemLabel(activeNavItem) : t('app.title')}
              </span>

              {pageContext.scope_label && (
                <span className="hidden sm:inline-flex items-center gap-1 ml-1.5 px-2 py-0.5 rounded-md bg-mapu-tint border border-mapu-navy/10 text-mapu-navy font-mono text-[11px] font-semibold truncate max-w-[180px]">
                  <MapPin className="w-3 h-3 text-mapu-gold-text shrink-0" />
                  <span className="truncate">{pageContext.scope_label}</span>
                </span>
              )}
            </nav>
          </div>

          {/* Right: Command Palette, System Health, Language, GAPPA, User Menu */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Command Palette Trigger */}
            <button
              type="button"
              onClick={() => {
                setCommandOpen(true);
                setCommandQuery('');
                setCommandIdx(0);
              }}
              aria-label={t('shell.commandSearch')}
              className="hidden md:inline-flex items-center gap-2 h-8 px-2.5 rounded-md border border-mapu-border bg-mapu-canvas/80 hover:bg-mapu-canvas hover:border-mapu-border-strong text-xs text-mapu-muted transition-colors w-44 xl:w-56 justify-between"
            >
              <span className="inline-flex items-center gap-1.5 truncate">
                <Search className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">{t('shell.commandSearch')}</span>
              </span>
              <kbd className="inline-flex items-center gap-0.5 px-1.5 py-0.5 text-[10px] font-mono font-semibold text-mapu-muted bg-white border border-mapu-border rounded">
                <Command className="w-2.5 h-2.5" />K
              </kbd>
            </button>

            {/* System Health & Notices Popover */}
            <div className="relative" ref={statusPopoverRef}>
              <button
                type="button"
                onClick={() => setStatusPopoverOpen((prev) => !prev)}
                aria-label={t('shell.systemHealth')}
                aria-expanded={statusPopoverOpen}
                title={t('shell.systemHealth')}
                className="h-8 px-2 sm:px-2.5 rounded-md border border-mapu-border bg-white hover:bg-mapu-canvas inline-flex items-center gap-1.5 text-xs font-medium text-mapu-text transition-colors"
              >
                <span
                  className={`w-2 h-2 rounded-full ${
                    systemHealthy ? 'bg-mapu-success' : 'bg-mapu-warning'
                  }`}
                />
                <Bell className="w-3.5 h-3.5 text-mapu-muted" />
                {notices.length > 0 && (
                  <span className="font-mono text-[10px] font-bold text-mapu-gold-text bg-mapu-gold-container px-1 rounded">
                    {notices.length}
                  </span>
                )}
              </button>

              {statusPopoverOpen && (
                <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-24px)] bg-white rounded-lg border border-mapu-border shadow-popover p-4 space-y-3 z-40">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-mapu-navy">
                      <Activity className="w-3.5 h-3.5" />
                      <span>{t('shell.systemHealth')}</span>
                    </div>
                    <button
                      type="button"
                      onClick={refreshReadiness}
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-mapu-navy hover:underline"
                    >
                      <RefreshCw className="w-3 h-3" />
                      <span>{t('common.refresh')}</span>
                    </button>
                  </div>

                  <div className="space-y-1.5 text-xs">
                    <div className="flex items-center justify-between py-1 border-b border-mapu-border/70">
                      <span className="text-mapu-muted">PostgreSQL</span>
                      <span
                        className={`font-mono font-semibold ${
                          readiness?.database === 'ok' ? 'text-mapu-success' : 'text-mapu-red'
                        }`}
                      >
                        {readiness?.database || t('common.unavailable')}
                      </span>
                    </div>
                    <div className="flex items-center justify-between py-1 border-b border-mapu-border/70">
                      <span className="text-mapu-muted">{t('gappa.statusQdrantLabel')}</span>
                      <span className="font-mono font-semibold text-mapu-navy">
                        {readiness?.dependencies?.qdrant?.reachable
                          ? `Healthy (${readiness.dependencies.qdrant.points_count ?? 0} pts)`
                          : t('common.unavailable')}
                      </span>
                    </div>
                    <div className="flex items-center justify-between py-1 border-b border-mapu-border/70">
                      <span className="text-mapu-muted">{t('gappa.statusLlmLabel')}</span>
                      <span className="font-mono font-semibold text-mapu-navy">
                        {readiness?.dependencies?.ai_provider?.llm_configured
                          ? readiness.dependencies.ai_provider.provider
                          : t('gappa.statusNotConfigured')}
                      </span>
                    </div>
                  </div>

                  <div className="pt-1 space-y-1.5">
                    <div className="text-[11px] font-bold text-mapu-navy">
                      {t('shell.notifications')}
                    </div>
                    {notices.length === 0 ? (
                      <div className="text-[11px] text-mapu-muted">{t('shell.noNotifications')}</div>
                    ) : (
                      <div className="max-h-36 overflow-y-auto space-y-1">
                        {notices.map((n) => (
                          <Link
                            key={n.id}
                            href={n.href}
                            onClick={() => setStatusPopoverOpen(false)}
                            className="block rounded-md border border-mapu-border bg-mapu-canvas/60 hover:bg-mapu-tint/60 px-2.5 py-1.5 text-[11px] text-mapu-text leading-snug"
                          >
                            {n.text}
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="rounded-md bg-mapu-gold-container border border-mapu-gold/50 px-2.5 py-1.5 text-[11px] text-mapu-gold-text">
                    {t('app.syntheticBanner')}
                  </div>

                  {readinessCheckedAt && (
                    <div className="text-[10px] font-mono text-mapu-muted text-right">
                      Checked {readinessCheckedAt}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Global Language Selector */}
            <div className="inline-flex items-center gap-1 h-8 rounded-md border border-mapu-border bg-white px-2">
              <Globe className="w-3.5 h-3.5 text-mapu-navy shrink-0" />
              <select
                aria-label={t('app.language')}
                value={locale}
                onChange={(e) => setLocale(e.target.value as SupportedLocale)}
                className="bg-transparent text-xs font-semibold text-mapu-navy focus:outline-none cursor-pointer"
              >
                {LOCALE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            {/* GAPPA Copilot Launcher (Authorised Admin/Researcher only, hidden when already on /gappa) */}
            {canUseGappa && !isGappaFullPage && (
              <button
                type="button"
                onClick={toggleGappa}
                aria-expanded={gappaOpen}
                aria-label={t('gappa.toggleLabel')}
                className={`h-8 inline-flex items-center gap-1.5 px-2.5 rounded-md text-xs font-semibold transition-all shadow-xs ${
                  gappaOpen
                    ? 'bg-mapu-gold text-mapu-deep ring-1 ring-mapu-gold-text/30'
                    : 'bg-mapu-navy text-white hover:bg-mapu-secondary'
                }`}
              >
                <GappaCharacter
                  size={20}
                  state={ragOperational ? 'idle' : 'error'}
                  decorative
                />
                <span className="hidden sm:inline">{t('gappa.toggleLabel')}</span>
              </button>
            )}

            {/* User Account Popover (visible on all viewports for quick profile & sign-out access) */}
            <div className="relative hidden sm:block" ref={userMenuRef}>
              <button
                type="button"
                onClick={() => setUserMenuOpen((prev) => !prev)}
                aria-label="Account menu"
                aria-expanded={userMenuOpen}
                className="h-8 pl-1 pr-2 rounded-md border border-mapu-border bg-white hover:bg-mapu-canvas inline-flex items-center gap-1.5 transition-colors"
              >
                <span className="w-6 h-6 rounded-full bg-mapu-navy text-mapu-gold font-mono text-[10px] font-bold inline-flex items-center justify-center">
                  {getInitials(user?.display_name)}
                </span>
                <ChevronDown className="w-3 h-3 text-mapu-muted" />
              </button>

              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-60 bg-white rounded-lg border border-mapu-border shadow-popover py-1.5 z-40">
                  <div className="px-3 py-2 border-b border-mapu-border">
                    <div className="text-xs font-bold text-mapu-navy truncate">
                      {user?.display_name}
                    </div>
                    <div className="text-[11px] text-mapu-muted truncate">{user?.email}</div>
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {user?.roles.map((r) => (
                        <span
                          key={r}
                          className="px-1.5 py-0.5 rounded bg-mapu-tint text-mapu-navy text-[9.5px] font-bold uppercase"
                        >
                          {r}
                        </span>
                      ))}
                    </div>
                  </div>
                  <Link
                    href="/settings"
                    onClick={() => setUserMenuOpen(false)}
                    className="flex items-center gap-2 px-3 py-2 text-xs font-medium text-mapu-text hover:bg-mapu-canvas"
                  >
                    <Settings className="w-3.5 h-3.5 text-mapu-muted" />
                    <span>{t('nav.settings')}</span>
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-3 py-2 text-xs font-semibold text-mapu-red hover:bg-red-50 text-left"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                    <span>{t('app.signOut')}</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Main Workspace Surface */}
        <main className={`flex-1 min-w-0 ${isGappaFullPage ? 'pb-16 lg:pb-0' : 'pb-20 lg:pb-8'}`}>
          {isGappaFullPage ? (
            children
          ) : (
            <div className="max-w-[1560px] mx-auto px-3.5 sm:px-6 lg:px-8 py-5 sm:py-6">
              {children}
            </div>
          )}
        </main>
      </div>

      {/* Persistent GAPPA Quick Drawer (hidden on dedicated /gappa full workspace and never mounted for Surveyors) */}
      {canUseGappa && !isGappaFullPage && <GappaDrawer />}

      {/* Command Palette Modal (Ctrl+K / Cmd+K) */}
      {commandOpen && (
        <div
          className="fixed inset-0 z-[70] flex items-start justify-center pt-[10vh] px-4"
          role="dialog"
          aria-modal="true"
          aria-label="Command palette"
        >
          <div
            className="fixed inset-0 bg-mapu-deep/50 backdrop-blur-[2px]"
            onClick={() => setCommandOpen(false)}
          />
          <div className="relative z-10 w-full max-w-lg bg-white rounded-xl border border-mapu-border shadow-elevated overflow-hidden">
            <div className="flex items-center gap-2.5 px-4 py-3 border-b border-mapu-border">
              <Search className="w-4 h-4 text-mapu-muted shrink-0" />
              <input
                type="text"
                autoFocus
                value={commandQuery}
                onChange={(e) => {
                  setCommandQuery(e.target.value);
                  setCommandIdx(0);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    setCommandIdx((i) => Math.min(i + 1, Math.max(0, commandActions.length - 1)));
                  } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    setCommandIdx((i) => Math.max(0, i - 1));
                  } else if (e.key === 'Enter' && commandActions[commandIdx]) {
                    e.preventDefault();
                    commandActions[commandIdx].run();
                    setCommandOpen(false);
                  }
                }}
                placeholder={t('shell.commandSearch')}
                className="flex-1 text-sm text-mapu-text placeholder:text-mapu-muted focus:outline-none"
              />
              <button
                type="button"
                onClick={() => setCommandOpen(false)}
                className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-mapu-canvas border border-mapu-border text-mapu-muted"
              >
                ESC
              </button>
            </div>
            <div className="max-h-[60vh] overflow-y-auto divide-y divide-mapu-border/50">
              {commandActions.length === 0 ? (
                <div className="p-6 text-center text-xs text-mapu-muted">
                  {t('shell.commandEmpty')}
                </div>
              ) : (
                commandActions.map((act, idx) => (
                  <button
                    key={act.id}
                    type="button"
                    onMouseEnter={() => setCommandIdx(idx)}
                    onClick={() => {
                      act.run();
                      setCommandOpen(false);
                    }}
                    className={`w-full px-4 py-2.5 text-left flex items-center justify-between gap-3 text-xs transition-colors ${
                      idx === commandIdx
                        ? 'bg-mapu-tint text-mapu-navy font-semibold'
                        : 'text-mapu-text'
                    }`}
                  >
                    <span className="truncate">{act.label}</span>
                    <span className="text-[10px] font-mono uppercase text-mapu-muted shrink-0">
                      {act.category}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Mobile Bottom Compact Bar (hidden on full-page /gappa so composer sits cleanly above keyboard) */}
      {!isGappaFullPage && (
        <nav
          className="lg:hidden fixed bottom-0 inset-x-0 z-20 bg-white/95 backdrop-blur-md border-t border-mapu-border survey-safe-bottom"
          aria-label="Mobile Navigation"
        >
          <div className="grid grid-cols-5 h-14">
            {mobileQuickLinks.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.to || pathname.startsWith(`${item.to}/`);
              return (
                <Link
                  key={item.to}
                  href={item.to}
                  aria-current={isActive ? 'page' : undefined}
                  className={`flex flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium min-w-0 ${
                    isActive ? 'text-mapu-navy font-semibold' : 'text-mapu-muted'
                  }`}
                >
                  <Icon className="w-[18px] h-[18px] shrink-0" />
                  <span className="truncate">{item.shortLabel}</span>
                </Link>
              );
            })}
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="flex flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium text-mapu-muted hover:text-mapu-navy"
            >
              <MoreHorizontal className="w-[18px] h-[18px] shrink-0" />
              <span>More</span>
            </button>
          </div>
        </nav>
      )}
    </div>
  );
}
