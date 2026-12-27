'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { BookOpen, Globe, LogOut, MapPin, Menu, ShieldCheck, Users, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '../i18n';
import { UnauthorizedPage } from '../screens/UnauthorizedPage';

export function CandidateShell({ children }: { children: React.ReactNode }) {
  const { user, mfaRequired, loading, logout } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();
  const pathname = usePathname() || '/candidate/geospatial';
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace('/login?portal=candidate');
    } else if (mfaRequired) {
      router.replace('/mfa');
    }
  }, [loading, user, mfaRequired, router]);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  if (loading || !user || mfaRequired) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-mapu-muted bg-mapu-canvas">
        {t('app.loading')}
      </div>
    );
  }

  const allowed =
    user.roles.includes('CANDIDATE') ||
    user.roles.includes('ADMIN') ||
    user.roles.includes('RESEARCHER');

  if (!allowed) {
    return <UnauthorizedPage />;
  }

  // Candidate portal navigation MUST contain ONLY:
  // 1. Geospatial (landing page & default dashboard with voter list & booth analysis)
  // 2. Cadre Directory (scoped party cadre list)
  // 3. Research Summary (published research summaries)
  const navLinks = [
    {
      href: '/candidate/geospatial',
      label: 'Geospatial',
      icon: MapPin,
      active: pathname === '/candidate/geospatial' || pathname.startsWith('/candidate/geospatial/'),
    },
    {
      href: '/candidate/cadres',
      label: 'Cadre Directory',
      icon: Users,
      active: pathname === '/candidate/cadres' || pathname.startsWith('/candidate/cadres/'),
    },
    {
      href: '/candidate/research-summary',
      label: 'Research Summary',
      icon: BookOpen,
      active:
        pathname === '/candidate/research-summary' ||
        pathname.startsWith('/candidate/research-summary/'),
    },
  ];

  const handleLogout = async () => {
    await logout();
    router.push('/portal');
  };

  return (
    <div className="min-h-screen bg-mapu-canvas text-mapu-text flex flex-col lg:flex-row">
      {/* Executive Candidate Sidebar */}
      <aside
        aria-label="Candidate Portal Navigation"
        className="hidden lg:flex lg:flex-col lg:fixed lg:inset-y-0 lg:w-[256px] z-30 bg-mapu-deep text-white border-r border-white/[0.08]"
      >
        <div className="h-[60px] px-4 border-b border-white/[0.08] flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-full bg-white p-[2px] flex items-center justify-center shrink-0 ring-1 ring-mapu-gold/40 overflow-hidden">
            <img
              src="/logo.png"
              alt="mapU"
              width={32}
              height={32}
              className="w-full h-full rounded-full object-cover"
            />
          </div>
          <div className="min-w-0">
            <div className="text-[17px] font-bold tracking-tight text-white leading-none">mapU</div>
            <div className="text-[9.5px] text-mapu-gold uppercase tracking-[0.1em] font-semibold mt-1">
              CANDIDATE PORTAL
            </div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1">
          <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.09em] text-slate-400/80">
            Constituency Briefings
          </div>
          {navLinks.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={item.active ? 'page' : undefined}
                className={`relative flex items-center gap-2.5 h-10 px-3 rounded-md text-[13.5px] font-medium transition-colors ${
                  item.active
                    ? 'bg-white/[0.12] text-white font-semibold'
                    : 'text-slate-300/90 hover:bg-white/[0.06] hover:text-white'
                }`}
              >
                {item.active && (
                  <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r bg-mapu-gold" />
                )}
                <Icon
                  className={`w-[18px] h-[18px] shrink-0 ${
                    item.active ? 'text-mapu-gold' : 'text-slate-400'
                  }`}
                />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-white/[0.08] bg-black/15 space-y-2.5">
          <div className="rounded-md bg-white/[0.06] border border-white/10 px-3 py-2 text-[11px] text-slate-300 flex items-start gap-2">
            <ShieldCheck className="w-4 h-4 text-mapu-gold shrink-0 mt-0.5" />
            <span>Read-only aggregates, booth voter lists, cadre directory &amp; published research.</span>
          </div>
          <div className="px-1">
            <div className="text-xs font-semibold text-white truncate">{user.display_name}</div>
            <div className="text-[11px] text-slate-400 truncate">{user.email}</div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="w-full h-8 flex items-center justify-center gap-2 rounded-md bg-white/[0.06] hover:bg-white/[0.12] border border-white/10 text-xs font-medium text-slate-200"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>{t('app.signOut')}</span>
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="lg:hidden fixed inset-0 z-50 flex" role="dialog" aria-modal="true">
          <div className="fixed inset-0 bg-mapu-deep/60" onClick={() => setMobileMenuOpen(false)} />
          <aside className="relative z-10 w-[264px] bg-mapu-deep text-white flex flex-col">
            <div className="h-[60px] px-4 border-b border-white/10 flex items-center justify-between">
              <span className="font-bold text-sm text-mapu-gold uppercase tracking-wider">
                Candidate Portal
              </span>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close menu"
                className="p-1.5 rounded text-slate-300 hover:bg-white/10"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <nav className="flex-1 p-3 space-y-1">
              {navLinks.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-2.5 h-10 px-3 rounded-md text-sm font-medium ${
                      item.active ? 'bg-white/15 text-white' : 'text-slate-300'
                    }`}
                  >
                    <Icon className="w-4 h-4 text-mapu-gold" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
            <div className="p-3 border-t border-white/10">
              <button
                type="button"
                onClick={handleLogout}
                className="w-full h-9 rounded-md bg-white/10 text-xs font-semibold flex items-center justify-center gap-2"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span>{t('app.signOut')}</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 lg:pl-[256px]">
        <header className="sticky top-0 z-20 h-[60px] bg-white/95 backdrop-blur-md border-b border-mapu-border px-4 sm:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open menu"
              className="lg:hidden w-9 h-9 inline-flex items-center justify-center rounded-md text-mapu-navy hover:bg-mapu-canvas"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="inline-flex items-center px-2 py-0.5 rounded bg-mapu-tint border border-mapu-navy/15 text-mapu-navy text-[10.5px] font-bold uppercase tracking-wider shrink-0">
              Candidate Portal
            </span>
            <span className="text-sm font-semibold text-mapu-navy truncate">
              {navLinks.find((n) => n.active)?.label || 'Geospatial'}
            </span>
          </div>

          <div className="flex items-center gap-2 shrink-0">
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
            <button
              type="button"
              onClick={handleLogout}
              className="hidden sm:inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md border border-mapu-border bg-white hover:bg-mapu-canvas text-xs font-semibold text-mapu-navy"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>{t('app.signOut')}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 min-w-0 pb-20 lg:pb-8">
          <div className="max-w-[1520px] mx-auto px-4 sm:px-6 lg:px-8 py-5 sm:py-6">
            {children}
          </div>
        </main>
      </div>

      {/* Mobile Bottom Nav (3 items: Geospatial, Cadre Directory & Research Summary) */}
      <nav
        aria-label="Candidate Mobile Navigation"
        className="lg:hidden fixed bottom-0 inset-x-0 z-20 bg-white/95 backdrop-blur-md border-t border-mapu-border survey-safe-bottom"
      >
        <div className="grid grid-cols-3 h-14">
          {navLinks.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={item.active ? 'page' : undefined}
                className={`flex flex-col items-center justify-center gap-0.5 text-[11px] font-semibold ${
                  item.active ? 'text-mapu-navy' : 'text-mapu-muted'
                }`}
              >
                <Icon className="w-[18px] h-[18px]" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
