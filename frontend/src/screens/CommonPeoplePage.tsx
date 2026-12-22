'use client';

import Link from 'next/link';
import { ArrowLeft, Globe, Info, ShieldCheck } from 'lucide-react';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '../i18n';

export function CommonPeoplePage() {
  const { locale, setLocale, t } = useLocale();

  return (
    <div className="min-h-screen bg-mapu-canvas text-mapu-text flex flex-col">
      <header className="bg-mapu-deep text-white border-b border-mapu-secondary">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <img src="/logo.png" alt="mapU" className="w-8 h-8 rounded bg-white p-0.5 object-contain" />
            <span className="font-bold text-base">{t('app.title')}</span>
          </div>
          <div className="inline-flex items-center gap-1.5 rounded-md border border-white/20 bg-mapu-secondary px-2.5 py-1">
            <Globe className="w-3.5 h-3.5 text-mapu-gold" />
            <select
              aria-label={t('app.language')}
              value={locale}
              onChange={(e) => setLocale(e.target.value as SupportedLocale)}
              className="bg-transparent text-xs font-semibold text-white focus:outline-none"
            >
              {LOCALE_OPTIONS.map((opt) => (
                <option key={opt.code} value={opt.code} className="text-mapu-text">
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 py-10 space-y-6">
        <Link
          href="/portal"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-mapu-navy hover:text-mapu-secondary"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>{t('portal.backToPortals')}</span>
        </Link>

        <div className="bg-white rounded-lg border border-mapu-border p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-md bg-mapu-tint text-mapu-navy flex items-center justify-center">
                <Info className="w-5 h-5" />
              </div>
              <h1 className="text-xl font-bold text-mapu-navy">{t('public.heading')}</h1>
            </div>
            <span className="px-2.5 py-1 rounded bg-mapu-surface text-mapu-navy border border-mapu-border text-xs font-semibold">
              {t('public.badge')}
            </span>
          </div>
          <p className="text-sm text-mapu-text leading-relaxed">{t('public.notice')}</p>
        </div>

        <div className="bg-white rounded-lg border border-mapu-border p-6 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-mapu-navy">{t('public.feedbackHeading')}</h2>
            <span className="px-2 py-0.5 rounded bg-mapu-gold-container text-mapu-gold-text text-[11px] font-semibold">
              {t('common.unavailable')}
            </span>
          </div>
          <p className="text-xs text-mapu-muted leading-relaxed">
            {t('public.feedbackUnavailable')}
          </p>
        </div>

        <div className="rounded-lg bg-mapu-tint border border-mapu-navy/15 p-4 flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-mapu-navy shrink-0 mt-0.5" />
          <p className="text-xs text-mapu-navy leading-relaxed">{t('public.privacyGuarantee')}</p>
        </div>
      </main>
    </div>
  );
}
