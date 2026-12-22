'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, Eye, EyeOff, Globe, HelpCircle, Lock, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale, type TranslationKey } from '../i18n';
import { ApiError } from '../api/client';
import type { RoleCode } from '../types';

export function getDefaultRouteForRoles(roles: RoleCode[]): string {
  if (roles.includes('ADMIN') || roles.includes('RESEARCHER')) return '/command-centre';
  if (roles.includes('CANDIDATE')) return '/candidate/geospatial';
  if (roles.includes('COORDINATOR')) return '/coordinator';
  if (roles.includes('FIELD_WORKER')) return '/field';
  if (roles.includes('AUDITOR')) return '/governance';
  return '/unauthorized';
}

const PORTAL_TITLES: Record<string, TranslationKey> = {
  admin: 'portal.adminTitle',
  researcher: 'portal.researcherTitle',
  surveyor: 'portal.surveyorTitle',
  coordinator: 'portal.coordinatorTitle',
  auditor: 'portal.auditorTitle',
};

const PORTAL_CUSTOM_TITLES: Record<string, string> = {
  admin: 'Company Admin Portal',
  candidate: 'Candidate Portal',
};

export function LoginPage() {
  const { user, mfaRequired, login, verifyMfa } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();
  const searchParams = useSearchParams();

  const portalParam = (searchParams?.get('portal') || '').toLowerCase();
  const portalLabelKey = PORTAL_TITLES[portalParam];
  const portalCustomTitle = PORTAL_CUSTOM_TITLES[portalParam];
  const resolvedPortalTitle = portalCustomTitle || (portalLabelKey ? t(portalLabelKey) : null);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [mfaCode, setMfaCode] = useState('');
  const [showRecovery, setShowRecovery] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user && !mfaRequired) {
      router.replace(getDefaultRouteForRoles(user.roles));
    }
  }, [user, mfaRequired, router]);

  if (user && !mfaRequired) {
    return null;
  }

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setErrorCode(null);
    setSubmitting(true);
    try {
      const res = await login(email.trim(), password);
      if (!res.mfa_required) {
        router.replace(getDefaultRouteForRoles(res.user.roles));
      } else {
        router.replace('/mfa');
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        setErrorCode(err.code);
      } else {
        setError(t('login.errorFallback'));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleMfa = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setErrorCode(null);
    setSubmitting(true);
    try {
      const principal = await verifyMfa(mfaCode.trim());
      router.replace(getDefaultRouteForRoles(principal.roles));
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
        setErrorCode(err.code);
      } else {
        setError(t('login.errorFallback'));
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[100dvh] bg-mapu-canvas flex flex-col justify-center py-8 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-[420px]">
        <div className="mb-5 flex items-center justify-between gap-2">
          <Link
            href="/portal"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-mapu-navy hover:text-mapu-secondary"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t('portal.backToPortals')}</span>
          </Link>

          <div className="inline-flex items-center gap-1.5 h-8 rounded-md border border-mapu-border bg-white px-2">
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
        </div>

        <div className="flex flex-col items-center text-center">
          <div className="w-16 h-16 rounded-full bg-white p-1 border border-mapu-border shadow-card ring-2 ring-mapu-gold/30 overflow-hidden">
            <img
              src="/logo.png"
              alt="mapU"
              width={56}
              height={56}
              className="w-full h-full rounded-full object-cover"
            />
          </div>
          <h1 className="mt-4 text-[22px] font-bold text-mapu-navy tracking-[-0.02em]">
            {resolvedPortalTitle || t('login.heading')}
          </h1>
          <p className="mt-1 text-xs text-mapu-muted max-w-xs leading-relaxed">
            {t('login.subheading')}
          </p>
        </div>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-[420px]">
        <div className="bg-white py-6 px-5 sm:px-6 shadow-card rounded-xl border border-mapu-border space-y-5">
          {resolvedPortalTitle && (
            <div className="rounded-lg bg-mapu-tint/80 border border-mapu-navy/10 px-3.5 py-2.5 text-xs text-mapu-navy flex items-start gap-2">
              <ShieldCheck className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
              <div>
                <span className="font-semibold">{t('login.portalHintPrefix')}:</span>{' '}
                {resolvedPortalTitle}.{' '}
                <span className="text-mapu-muted">{t('login.portalRbacNote')}</span>
              </div>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-mapu-red/30 bg-red-50 px-3.5 py-2.5 text-xs text-mapu-red"
            >
              <ShieldAlert className="w-4 h-4 mt-0.5 shrink-0" />
              <div className="space-y-1">
                <div className="font-semibold">{error}</div>
                {errorCode === 'RATE_LIMITED' && (
                  <div className="text-[11px] text-mapu-red/90">
                    {t('login.accountLockedNote')}
                  </div>
                )}
              </div>
            </div>
          )}

          {!mfaRequired ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label htmlFor="email" className="block text-xs font-semibold text-mapu-text mb-1.5">
                  Email or Login ID
                </label>
                <input
                  id="email"
                  type="text"
                  autoComplete="username"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-11 w-full rounded-lg border border-mapu-border bg-white px-3.5 text-sm text-mapu-text placeholder:text-mapu-subtle focus:border-mapu-navy focus:outline-none focus:ring-2 focus:ring-mapu-navy/10"
                  placeholder="Aditya Gaikwad or operator@..."
                />
              </div>

              <div>
                <label htmlFor="password" className="block text-xs font-semibold text-mapu-text mb-1.5">
                  {t('login.password')}
                </label>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-11 w-full rounded-lg border border-mapu-border bg-white px-3.5 pr-11 text-sm text-mapu-text focus:border-mapu-navy focus:outline-none focus:ring-2 focus:ring-mapu-navy/10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute inset-y-0 right-0 w-10 inline-flex items-center justify-center text-mapu-muted hover:text-mapu-navy"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full h-11 flex items-center justify-center gap-2 rounded-lg bg-mapu-navy px-4 text-sm font-semibold text-white hover:bg-mapu-secondary active:bg-mapu-deep disabled:opacity-50 transition-colors shadow-xs"
              >
                <Lock className="w-4 h-4" />
                <span>{submitting ? t('login.submitting') : t('login.submit')}</span>
              </button>
            </form>
          ) : (
            <form onSubmit={handleMfa} className="space-y-4">
              <div className="rounded-lg bg-mapu-tint border border-mapu-navy/20 p-3.5 space-y-1">
                <div className="text-xs font-bold text-mapu-navy">{t('login.mfaHeading')}</div>
                <p className="text-xs text-mapu-navy/90">{t('login.mfaPrompt')}</p>
              </div>
              <div>
                <label htmlFor="mfaCode" className="block text-xs font-semibold text-mapu-text mb-1.5">
                  {t('login.mfaCode')}
                </label>
                <input
                  id="mfaCode"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  className="h-11 w-full rounded-lg border border-mapu-border px-3.5 text-sm font-mono tracking-widest text-mapu-text focus:border-mapu-navy focus:outline-none focus:ring-2 focus:ring-mapu-navy/10"
                  placeholder="123456"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full h-11 rounded-lg bg-mapu-navy px-4 text-sm font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50 transition-colors"
              >
                {submitting ? t('login.mfaVerifying') : t('login.mfaSubmit')}
              </button>
            </form>
          )}

          {/* Institutional Password Recovery Guidance */}
          <div className="pt-3.5 border-t border-mapu-border space-y-2">
            <div className="flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => setShowRecovery((prev) => !prev)}
                className="inline-flex items-center gap-1.5 text-xs font-medium text-mapu-muted hover:text-mapu-navy"
              >
                <HelpCircle className="w-3.5 h-3.5" />
                <span>{t('login.recoveryToggle')}</span>
              </button>
              <Link
                href="/recovery"
                className="text-xs font-semibold text-mapu-navy hover:underline"
              >
                {t('login.recoveryHeading')}
              </Link>
            </div>
            {showRecovery && (
              <div className="rounded-lg bg-mapu-canvas border border-mapu-border p-3 text-xs text-mapu-muted space-y-1">
                <div className="font-semibold text-mapu-navy">{t('login.recoveryHeading')}</div>
                <p className="leading-relaxed">{t('login.recoveryUnavailable')}</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
