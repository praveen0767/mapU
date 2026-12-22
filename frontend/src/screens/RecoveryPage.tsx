'use client';

import Link from 'next/link';
import { ArrowLeft, Globe, ShieldCheck } from 'lucide-react';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '@/i18n';

export function RecoveryPage() {
  const { locale, setLocale, t } = useLocale();

  return (
    <div className="min-h-screen bg-mapu-canvas flex flex-col justify-center py-10 px-4 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md">
        <div className="mb-4 flex items-center justify-between">
          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-mapu-navy hover:text-mapu-secondary"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>{t('portal.backToPortals')}</span>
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
          {t('login.recoveryHeading')}
        </h1>
        <p className="mt-1 text-center text-xs text-mapu-muted">{t('login.subheading')}</p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-white py-7 px-6 shadow-sm rounded-lg border border-mapu-border space-y-5">
          <div className="rounded-md bg-mapu-gold-container border border-mapu-gold p-4 flex items-start gap-3">
            <ShieldCheck className="w-5 h-5 text-mapu-gold-text shrink-0 mt-0.5" />
            <div className="space-y-1">
              <div className="text-xs font-bold uppercase text-mapu-gold-text">
                {t('common.unavailable')}
              </div>
              <p className="text-xs text-mapu-text leading-relaxed">
                {t('login.recoveryUnavailable')}
              </p>
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-mapu-border">
            <Link
              href="/login"
              className="text-xs font-semibold text-mapu-navy hover:underline"
            >
              {t('login.submit')}
            </Link>
            <Link
              href="/portal"
              className="text-xs font-medium text-mapu-muted hover:text-mapu-navy"
            >
              {t('portal.backToPortals')}
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
