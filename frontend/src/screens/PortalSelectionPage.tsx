'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  ArrowRight,
  BarChart3,
  ClipboardCheck,
  FolderKanban,
  Globe,
  Info,
  Lock,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '../i18n';
import { getDefaultRouteForRoles } from './LoginPage';

export function PortalSelectionPage() {
  const { user, mfaRequired } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();

  useEffect(() => {
    if (user && !mfaRequired) {
      router.replace(getDefaultRouteForRoles(user.roles));
    }
  }, [user, mfaRequired, router]);

  if (user && !mfaRequired) {
    return null;
  }

  const primaryPortals = [
    {
      key: 'admin',
      to: '/login?portal=admin',
      title: 'Company Admin Portal',
      desc: 'Full operational administration, next-day booth assignment planner, booth registry, research approvals, and governance.',
      badge: t('portal.statusActive'),
      icon: Users,
    },
    {
      key: 'candidate',
      to: '/login?portal=candidate',
      title: 'Candidate Portal',
      desc: 'Restricted executive read-only workspace featuring Geospatial aggregate coverage and published Research Summaries.',
      badge: t('portal.statusActive'),
      icon: ShieldCheck,
    },
    {
      key: 'researcher',
      to: '/login?portal=researcher',
      title: t('portal.researcherTitle'),
      desc: t('portal.researcherDesc'),
      badge: t('portal.statusActive'),
      icon: BarChart3,
    },
    {
      key: 'surveyor',
      to: '/login?portal=surveyor',
      title: t('portal.surveyorTitle'),
      desc: t('portal.surveyorDesc'),
      badge: t('portal.statusActive'),
      icon: ClipboardCheck,
    },
  ];

  const staffPortals = [
    {
      key: 'coordinator',
      to: '/login?portal=coordinator',
      title: t('portal.coordinatorTitle'),
      desc: t('portal.coordinatorDesc'),
      badge: t('portal.statusActive'),
      icon: FolderKanban,
    },
    {
      key: 'auditor',
      to: '/login?portal=auditor',
      title: t('portal.auditorTitle'),
      desc: t('portal.auditorDesc'),
      badge: t('portal.statusActive'),
      icon: ShieldCheck,
    },
  ];

  return (
    <div className="min-h-screen bg-mapu-canvas text-mapu-text flex flex-col">
      {/* Institutional Navy Header */}
      <header className="bg-mapu-deep text-white border-b border-white/10">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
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
              <div className="text-[17px] font-bold tracking-tight leading-none">{t('app.title')}</div>
              <div className="text-[9.5px] text-mapu-gold uppercase tracking-[0.1em] font-semibold mt-1 truncate">
                {t('app.subtitle')}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <span className="hidden md:inline-flex items-center px-2.5 py-1 rounded-md bg-white/[0.08] border border-mapu-gold/30 text-mapu-gold text-[11px] font-medium">
              {t('app.syntheticBanner')}
            </span>
            <div className="inline-flex items-center gap-1.5 h-8 rounded-md border border-white/15 bg-white/[0.08] px-2">
              <Globe className="w-3.5 h-3.5 text-mapu-gold shrink-0" />
              <select
                aria-label={t('app.language')}
                value={locale}
                onChange={(e) => setLocale(e.target.value as SupportedLocale)}
                className="bg-transparent text-xs font-semibold text-white focus:outline-none cursor-pointer"
              >
                {LOCALE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code} className="text-mapu-text bg-white">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-8 sm:py-12 space-y-9">
        <div className="max-w-2xl space-y-2">
          <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.11em] text-mapu-gold-text">
            <span className="w-1.5 h-1.5 rounded-full bg-mapu-gold" />
            <span>Institutional Access Gateway</span>
          </div>
          <h1 className="text-2xl sm:text-[30px] font-bold text-mapu-navy tracking-[-0.02em] leading-tight">
            {t('portal.heading')}
          </h1>
          <p className="text-sm text-mapu-muted leading-relaxed">{t('portal.subheading')}</p>
        </div>

        {/* Primary Authorised Portals */}
        <section className="space-y-3.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-mapu-muted">
            {t('portal.selectPortal')}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {primaryPortals.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.key}
                  href={item.to}
                  className="group mapu-panel-interactive p-5 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <div className="w-10 h-10 rounded-lg bg-mapu-tint text-mapu-navy flex items-center justify-center group-hover:bg-mapu-navy group-hover:text-mapu-gold transition-colors">
                        <Icon className="w-5 h-5" />
                      </div>
                      <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md bg-mapu-success-container text-mapu-success border border-mapu-success/20 text-[10.5px] font-semibold">
                        <span className="w-1.5 h-1.5 rounded-full bg-mapu-success" />
                        {item.badge}
                      </span>
                    </div>
                    <h3 className="mt-4 text-[15px] font-semibold text-mapu-navy">{item.title}</h3>
                    <p className="mt-1.5 text-xs text-mapu-muted leading-relaxed">{item.desc}</p>
                  </div>
                  <div className="mt-5 pt-3 border-t border-mapu-border flex items-center justify-between text-xs font-semibold text-mapu-navy">
                    <span>{t('portal.enterPortal')}</span>
                    <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-0.5" />
                  </div>
                </Link>
              );
            })}
          </div>
        </section>

        {/* Other Authorised Staff */}
        <section className="space-y-3.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-mapu-muted">
            {t('portal.otherStaff')}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {staffPortals.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.key}
                  href={item.to}
                  className="group mapu-panel-interactive p-5 flex items-start justify-between gap-4"
                >
                  <div className="flex items-start gap-3.5 min-w-0">
                    <div className="w-9 h-9 rounded-lg bg-mapu-tint text-mapu-navy flex items-center justify-center shrink-0">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-mapu-navy">{item.title}</h3>
                        <span className="px-2 py-0.5 rounded-md bg-mapu-success-container text-mapu-success border border-mapu-success/20 text-[10px] font-semibold">
                          {item.badge}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-mapu-muted leading-relaxed">{item.desc}</p>
                    </div>
                  </div>
                  <ArrowRight className="w-4 h-4 text-mapu-navy shrink-0 mt-1 transition-transform group-hover:translate-x-0.5" />
                </Link>
              );
            })}
          </div>
        </section>

        {/* Proposed & Separate Public Portals */}
        <section className="space-y-3.5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.08em] text-mapu-muted">
            {t('portal.publicAndProposed')}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Link
              href="/cadre"
              className="group bg-white rounded-lg border border-mapu-gold/60 p-5 flex items-start justify-between gap-4 hover:border-mapu-navy transition-colors shadow-xs"
            >
              <div className="flex items-start gap-3.5 min-w-0">
                <div className="w-9 h-9 rounded-lg bg-mapu-gold-container text-mapu-gold-text flex items-center justify-center shrink-0">
                  <Lock className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-mapu-navy">{t('portal.cadreTitle')}</h3>
                    <span className="px-2 py-0.5 rounded-md bg-mapu-gold-container text-mapu-gold-text border border-mapu-gold/70 text-[10px] font-semibold">
                      {t('portal.statusProposed')}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-mapu-muted leading-relaxed">
                    {t('portal.cadreDesc')}
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-mapu-gold-text shrink-0 mt-1" />
            </Link>

            <Link
              href="/public"
              className="group mapu-panel-interactive p-5 flex items-start justify-between gap-4"
            >
              <div className="flex items-start gap-3.5 min-w-0">
                <div className="w-9 h-9 rounded-lg bg-mapu-surface text-mapu-navy flex items-center justify-center shrink-0">
                  <Info className="w-4 h-4" />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-mapu-navy">
                      {t('portal.commonTitle')}
                    </h3>
                    <span className="px-2 py-0.5 rounded-md bg-mapu-surface text-mapu-muted border border-mapu-border text-[10px] font-semibold">
                      {t('portal.statusPublic')}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-mapu-muted leading-relaxed">
                    {t('portal.commonDesc')}
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 text-mapu-navy shrink-0 mt-1" />
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
