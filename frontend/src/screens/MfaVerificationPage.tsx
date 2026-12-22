'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Globe, ShieldAlert, ShieldCheck } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '@/i18n';
import { ApiError } from '@/api/client';
import { getDefaultRouteForRoles } from '@/screens/LoginPage';

export function MfaVerificationPage() {
  const { user, mfaRequired, loading, verifyMfa } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();

  const [mfaCode, setMfaCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (user && !mfaRequired) {
      router.replace(getDefaultRouteForRoles(user.roles));
    }
  }, [loading, user, mfaRequired, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const principal = await verifyMfa(mfaCode.trim());
      router.replace(getDefaultRouteForRoles(principal.roles));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('login.errorFallback'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-mapu-canvas flex flex-col justify-center py-10 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="mb-4 flex items-center justify-between">
          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-mapu-navy hover:text-mapu-secondary"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t('login.submit')}</span>
          </Link>

          <div className="inline-flex items-center gap-1.5 rounded-md border border-mapu-border bg-white px-2.5 py-1">
            <Globe className="w-3.5 h-3.5 text-mapu-navy" />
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

        <div className="flex justify-center">
          <img
            src="/logo.png"
            alt="mapU"
            className="w-16 h-16 rounded-lg bg-white p-1.5 border border-mapu-border shadow-sm object-contain"
          />
        </div>
        <h1 className="mt-4 text-center text-2xl font-bold text-mapu-navy tracking-tight">
          {t('login.mfaHeading')}
        </h1>
        <p className="mt-1 text-center text-xs text-mapu-muted">{t('login.subheading')}</p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-7 px-6 shadow-sm rounded-lg border border-mapu-border space-y-5">
          {error && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-md border border-mapu-red/30 bg-red-50 px-3.5 py-2.5 text-xs text-mapu-red"
            >
              <ShieldAlert className="w-4 h-4 mt-0.5 shrink-0" />
              <div className="font-semibold">{error}</div>
            </div>
          )}

          {!loading && !mfaRequired ? (
            <div className="space-y-4 text-center">
              <p className="text-xs text-mapu-muted leading-relaxed">{t('login.mfaPrompt')}</p>
              <Link
                href="/login"
                className="w-full min-h-[42px] inline-flex items-center justify-center rounded-md bg-mapu-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-mapu-secondary"
              >
                {t('login.submit')}
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="rounded-md bg-mapu-tint border border-mapu-navy/20 p-3 flex items-start gap-2.5">
                <ShieldCheck className="w-4 h-4 text-mapu-navy mt-0.5 shrink-0" />
                <p className="text-xs text-mapu-navy leading-relaxed">{t('login.mfaPrompt')}</p>
              </div>
              <div>
                <label htmlFor="mfaCode" className="block text-xs font-semibold text-mapu-text">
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
                  className="mt-1.5 block w-full rounded-md border border-mapu-border px-3.5 py-2.5 text-sm font-mono tracking-widest text-mapu-text focus:border-mapu-navy focus:outline-none"
                  placeholder="123456"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full min-h-[42px] rounded-md bg-mapu-navy px-4 py-2.5 text-sm font-semibold text-white hover:bg-mapu-secondary disabled:opacity-50 transition-colors"
              >
                {submitting ? t('login.mfaVerifying') : t('login.mfaSubmit')}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
