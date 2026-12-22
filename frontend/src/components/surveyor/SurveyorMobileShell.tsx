'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import {
  AlertCircle,
  Bell,
  CheckCircle2,
  ClipboardList,
  FileEdit,
  Globe,
  Home,
  Loader2,
  LogOut,
  MapPin,
  ShieldAlert,
  UserCircle2,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '@/i18n';
import { PasswordChangeGate } from '@/components/PasswordChangeGate';

export type SaveIndicatorState = 'idle' | 'unsaved' | 'saving' | 'saved' | 'error';

export function useOnlineStatus(): boolean {
  const [online, setOnline] = useState(true);
  useEffect(() => {
    if (typeof navigator !== 'undefined') {
      setOnline(navigator.onLine);
    }
    const handleOnline = () => setOnline(true);
    const handleOffline = () => setOnline(false);
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);
  return online;
}

export function SurveyNetworkStatus({ online }: { online: boolean }) {
  const { t } = useLocale();
  return (
    <span
      role="status"
      aria-live="polite"
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold shrink-0 ${
        online
          ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/30'
          : 'bg-red-500/25 text-red-100 border border-red-400/40'
      }`}
    >
      {online ? <Wifi className="w-3 h-3" /> : <WifiOff className="w-3 h-3" />}
      <span>{online ? t('mobileSurvey.online') : t('mobileSurvey.offline')}</span>
    </span>
  );
}

export function DraftSaveIndicator({
  state,
  lastSavedAt,
}: {
  state: SaveIndicatorState;
  lastSavedAt?: string | null;
}) {
  const { t } = useLocale();
  if (state === 'idle' && !lastSavedAt) return null;

  const timeLabel = lastSavedAt
    ? new Date(lastSavedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    : null;

  if (state === 'saving') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-white/15 text-white">
        <Loader2 className="w-3 h-3 animate-spin" />
        <span>{t('mobileSurvey.saving')}</span>
      </span>
    );
  }
  if (state === 'error') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-red-500/25 text-red-100 border border-red-400/40">
        <AlertCircle className="w-3 h-3" />
        <span>{t('mobileSurvey.saveFailed')}</span>
      </span>
    );
  }
  if (state === 'unsaved') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-mapu-gold/25 text-mapu-gold-light border border-mapu-gold/40">
        <span>{t('mobileSurvey.unsaved')}</span>
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10.5px] font-semibold bg-emerald-500/20 text-emerald-200 border border-emerald-400/30">
      <CheckCircle2 className="w-3 h-3" />
      <span>
        {t('mobileSurvey.saved')}
        {timeLabel ? ` ${timeLabel}` : ''}
      </span>
    </span>
  );
}

export function SurveyHeader({
  title,
  subtitle,
  saveState,
  lastSavedAt,
  online,
  alertCount = 0,
}: {
  title: string;
  subtitle?: string;
  saveState?: SaveIndicatorState;
  lastSavedAt?: string | null;
  online: boolean;
  alertCount?: number;
}) {
  const { user, logout } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();

  const handleLogout = async () => {
    await logout();
    router.push('/portal');
  };

  return (
    <header className="sticky top-0 z-30 bg-mapu-deep text-white border-b border-white/10 survey-safe-top shadow-xs">
      <div className="w-full max-w-[520px] mx-auto px-3 py-2.5 space-y-2">
        {/* Primary compact row */}
        <div className="flex items-center justify-between gap-2 min-w-0">
          <Link href="/field" className="flex items-center gap-2.5 min-w-0 flex-1">
            <div className="w-8 h-8 rounded-full bg-white p-[2px] flex items-center justify-center shrink-0 ring-1 ring-mapu-gold/40 overflow-hidden">
              <img
                src="/logo.png"
                alt="mapU"
                width={28}
                height={28}
                className="w-full h-full rounded-full object-cover"
              />
            </div>
            <div className="min-w-0">
              <div className="text-[14px] font-bold leading-tight text-white truncate">{title}</div>
              <div className="text-[11px] text-slate-300/90 truncate">
                {subtitle || user?.display_name || t('app.subtitle')}
              </div>
            </div>
          </Link>

          <div className="flex items-center gap-1 shrink-0">
            <Link
              href="/field/drafts"
              aria-label={t('mobileSurvey.navDrafts')}
              title={t('mobileSurvey.navDrafts')}
              className="relative w-9 h-9 inline-flex items-center justify-center rounded-lg bg-white/[0.08] hover:bg-white/15 text-slate-200 transition-colors"
            >
              <Bell className="w-4 h-4" />
              {alertCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-mapu-gold text-mapu-deep text-[9.5px] font-extrabold flex items-center justify-center">
                  {alertCount > 9 ? '9+' : alertCount}
                </span>
              )}
            </Link>

            <label className="sr-only" htmlFor="surveyor-lang-select">
              {t('app.language')}
            </label>
            <div className="inline-flex items-center gap-1 h-9 rounded-lg bg-white/[0.08] border border-white/15 px-1.5">
              <Globe className="w-3.5 h-3.5 text-mapu-gold shrink-0" />
              <select
                id="surveyor-lang-select"
                value={locale}
                onChange={(e) => setLocale(e.target.value as SupportedLocale)}
                className="bg-transparent text-[11.5px] font-semibold text-white focus:outline-none cursor-pointer max-w-[60px]"
              >
                {LOCALE_OPTIONS.map((opt) => (
                  <option key={opt.code} value={opt.code} className="text-mapu-navy bg-white">
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              aria-label={t('app.signOut')}
              title={t('app.signOut')}
              className="w-9 h-9 inline-flex items-center justify-center rounded-lg bg-white/[0.08] hover:bg-white/15 text-slate-200 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Status telemetry strip */}
        <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-white/[0.08] text-[11px]">
          <span className="text-slate-300/90 truncate min-w-0 font-medium">
            {user?.display_name}
          </span>
          <div className="flex items-center gap-1.5 shrink-0">
            {saveState && <DraftSaveIndicator state={saveState} lastSavedAt={lastSavedAt} />}
            <SurveyNetworkStatus online={online} />
          </div>
        </div>
      </div>
    </header>
  );
}

export function SurveyBottomBar({ children }: { children: React.ReactNode }) {
  return (
    <div className="sticky bottom-0 z-20 bg-white/95 backdrop-blur-md border-t border-mapu-border shadow-[0_-6px_20px_rgba(6,22,55,0.07)]">
      <div className="w-full max-w-[520px] mx-auto px-3.5 pt-3 survey-safe-bottom">
        {children}
      </div>
    </div>
  );
}

export function SurveyorTabNav() {
  const pathname = usePathname() || '/field';
  const { t } = useLocale();

  const tabs = [
    {
      href: '/field',
      label: t('mobileSurvey.navHome'),
      icon: Home,
      active: pathname === '/field' || pathname === '/surveyor',
    },
    {
      href: '/field/booths',
      label: t('mobileSurvey.navBooths'),
      icon: MapPin,
      active: pathname === '/field/booths' || pathname.startsWith('/field/booths/'),
    },
    {
      href: '/field/submissions',
      label: t('mobileSurvey.navInterviews'),
      icon: ClipboardList,
      active: pathname === '/field/submissions' || pathname === '/submissions',
    },
    {
      href: '/field/drafts',
      label: t('mobileSurvey.navDrafts'),
      icon: FileEdit,
      active: pathname === '/field/drafts',
    },
    {
      href: '/field/account',
      label: t('mobileSurvey.navAccount'),
      icon: UserCircle2,
      active: pathname === '/field/account',
    },
  ];

  return (
    <nav
      aria-label="Field Operations Navigation"
      className="sticky bottom-0 z-20 bg-white/95 backdrop-blur-md border-t border-mapu-border shadow-[0_-6px_20px_rgba(6,22,55,0.06)]"
    >
      <div className="w-full max-w-[520px] mx-auto grid grid-cols-5 survey-safe-bottom">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <Link
              key={tab.href}
              href={tab.href}
              aria-current={tab.active ? 'page' : undefined}
              className={`survey-touch-target relative flex flex-col items-center justify-center gap-0.5 py-2 px-0.5 text-[10px] font-semibold transition-colors min-w-0 ${
                tab.active ? 'text-mapu-navy' : 'text-mapu-muted'
              }`}
            >
              {tab.active && (
                <span className="absolute top-0 inset-x-3 h-[2.5px] rounded-b bg-mapu-navy" />
              )}
              <Icon className={`w-5 h-5 shrink-0 ${tab.active ? 'text-mapu-navy' : 'text-mapu-muted'}`} />
              <span className="truncate max-w-full">{tab.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}

export function SurveyorMobileShell({
  title,
  subtitle,
  saveState,
  lastSavedAt,
  alertCount = 0,
  bottomBar,
  showTabNav = false,
  children,
}: {
  title?: string;
  subtitle?: string;
  saveState?: SaveIndicatorState;
  lastSavedAt?: string | null;
  alertCount?: number;
  bottomBar?: React.ReactNode;
  showTabNav?: boolean;
  children: React.ReactNode;
}) {
  const { user, mfaRequired, loading } = useAuth();
  const { t } = useLocale();
  const router = useRouter();
  const online = useOnlineStatus();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace('/login');
    } else if (mfaRequired) {
      router.replace('/mfa');
    }
  }, [loading, user, mfaRequired, router]);

  if (loading || !user || mfaRequired) {
    return (
      <div className="min-h-[100dvh] flex flex-col items-center justify-center gap-2 bg-mapu-canvas text-sm text-mapu-muted px-4">
        <Loader2 className="w-6 h-6 animate-spin text-mapu-navy" />
        <span>{t('app.loading')}</span>
      </div>
    );
  }

  if (!user.roles.includes('FIELD_WORKER')) {
    return (
      <div className="min-h-[100dvh] flex flex-col bg-mapu-canvas">
        <SurveyHeader title={t('mobileSurvey.appTitle')} online={online} />
        <main className="w-full max-w-[520px] mx-auto px-4 py-8 flex-1">
          <div className="bg-white rounded-xl border border-mapu-border p-6 text-center space-y-3 shadow-xs">
            <ShieldAlert className="w-8 h-8 text-mapu-red mx-auto" />
            <h1 className="text-lg font-bold text-mapu-navy">Field Surveyor Access Required</h1>
            <p className="text-sm text-mapu-muted">
              This mobile survey workspace is restricted to accounts with the FIELD_WORKER role.
            </p>
            <Link
              href="/"
              className="survey-touch-target inline-flex items-center justify-center w-full rounded-xl bg-mapu-navy text-white text-sm font-semibold px-4"
            >
              Return to My Workspace
            </Link>
          </div>
        </main>
      </div>
    );
  }

  if (user.must_change_password) {
    return <PasswordChangeGate />;
  }

  return (
    <div className="min-h-[100dvh] flex flex-col bg-mapu-canvas text-mapu-text overflow-x-clip">
      <SurveyHeader
        title={title || t('mobileSurvey.appTitle')}
        subtitle={subtitle}
        saveState={saveState}
        lastSavedAt={lastSavedAt}
        online={online}
        alertCount={alertCount}
      />

      {!online && (
        <div
          role="alert"
          className="bg-red-50 border-b border-mapu-red/30 px-4 py-2.5 text-xs text-mapu-red font-medium"
        >
          <div className="w-full max-w-[520px] mx-auto flex items-center gap-2">
            <WifiOff className="w-4 h-4 shrink-0" />
            <span>{t('mobileSurvey.offlineBanner')}</span>
          </div>
        </div>
      )}

      <main className="w-full max-w-[520px] mx-auto px-3.5 pt-4 pb-8 flex-1 min-w-0">
        {children}
      </main>

      {bottomBar ? (
        <SurveyBottomBar>{bottomBar}</SurveyBottomBar>
      ) : showTabNav ? (
        <SurveyorTabNav />
      ) : null}
    </div>
  );
}
