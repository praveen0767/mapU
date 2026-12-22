'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import {
  ChevronDown,
  ChevronUp,
  Globe,
  HelpCircle,
  LogOut,
  MapPin,
  ShieldCheck,
  UserCircle2,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { LOCALE_OPTIONS, useLocale, type SupportedLocale } from '../i18n';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import type { SurveyorBoothSummary } from '../types';

const HELP_STEPS = [
  {
    id: 'booth',
    title: '1. Selecting an Assigned Booth',
    body: 'Open My Booths to view your authorised polling stations. Tap a booth to open its dedicated workspace.',
  },
  {
    id: 'start',
    title: '2. Starting an Anonymous Interview',
    body: 'Tap + Start New Interview inside a booth. The server generates a unique random ANON- reference with zero personal identity data.',
  },
  {
    id: 'consent',
    title: '3. Voluntary Consent Gate',
    body: 'Read the consent notice aloud. Proceed only if the participant accepts. Declining records the refusal and creates zero response records.',
  },
  {
    id: 'questions',
    title: '4. Completing & Editing Questions',
    body: 'Tap large choice cards or enter values. Use Back anytime before submission to correct any answer.',
  },
  {
    id: 'drafts',
    title: '5. Saving & Resuming Drafts',
    body: 'Tap Save Draft to commit progress to PostgreSQL. Open Drafts from the bottom bar to resume, edit, or delete unsubmitted drafts.',
  },
  {
    id: 'visits',
    title: '6. Visit 1 & Visit 2 Follow-Ups',
    body: 'Visit 2 unlocks only after Visit 1 is submitted. Reuse the same anonymous reference code for follow-up continuity.',
  },
  {
    id: 'submit',
    title: '7. Review & Final Submission',
    body: 'Check all responses on the Review screen, then tap Confirm & Submit. Submitted visits are locked in PostgreSQL and cannot be altered.',
  },
  {
    id: 'network',
    title: '8. Recovering Failed Requests',
    body: 'If mobile connectivity drops, wait for Online status in the header and tap Save Draft or Confirm & Submit again. Idempotency prevents duplicates.',
  },
];

export function SurveyorAccountPage() {
  const { user, logout } = useAuth();
  const { locale, setLocale, t } = useLocale();
  const router = useRouter();

  const [booths, setBooths] = useState<SurveyorBoothSummary[]>([]);
  const [openHelpId, setOpenHelpId] = useState<string | null>('booth');

  useEffect(() => {
    apiRequest<SurveyorBoothSummary[]>('/me/booths')
      .then(setBooths)
      .catch(() => setBooths([]));
  }, []);

  const handleSignOut = async () => {
    await logout();
    router.push('/portal');
  };

  return (
    <SurveyorMobileShell title={t('mobileSurvey.accountHeading')} showTabNav>
      <div className="space-y-4">
        {/* Authenticated Profile Card */}
        <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-3 shadow-xs">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-full bg-mapu-tint text-mapu-navy flex items-center justify-center shrink-0">
              <UserCircle2 className="w-7 h-7" />
            </div>
            <div className="min-w-0">
              <h1 className="text-base font-bold text-mapu-navy truncate">
                {user?.display_name}
              </h1>
              <div className="text-xs text-mapu-muted truncate">{user?.email}</div>
              <div className="flex flex-wrap gap-1 mt-1">
                {user?.roles.map((r) => (
                  <span
                    key={r}
                    className="px-2 py-0.5 rounded bg-mapu-tint text-mapu-navy text-[10px] font-bold uppercase"
                  >
                    {r}
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="rounded-lg bg-emerald-50/70 border border-emerald-200 px-3 py-2 flex items-center gap-2 text-xs text-emerald-800">
            <ShieldCheck className="w-4 h-4 shrink-0" />
            <span>Cookie + CSRF authenticated session · Zero PII policy active</span>
          </div>
        </div>

        {/* Permitted Geographic Scope */}
        <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-2.5 shadow-xs">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-mapu-navy">
            <MapPin className="w-4 h-4 text-mapu-gold-text" />
            <span>{t('mobileSurvey.permittedScope')}</span>
          </div>
          {booths.length === 0 ? (
            <div className="text-xs text-mapu-muted">{t('mobileSurvey.noAssignedBooths')}</div>
          ) : (
            <div className="divide-y divide-mapu-border text-xs">
              {booths.map((b) => (
                <div key={b.booth_id} className="py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-mono font-bold text-mapu-navy">{b.booth_code}</div>
                    <div className="text-mapu-muted truncate">{b.booth_name}</div>
                  </div>
                  <span className="font-mono text-[11px] text-mapu-muted shrink-0">
                    {b.constituency_code}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Language Preference */}
        <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-2.5 shadow-xs">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-mapu-navy">
            <Globe className="w-4 h-4 text-mapu-navy" />
            <span>{t('app.language')}</span>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {LOCALE_OPTIONS.map((opt) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLocale(opt.code as SupportedLocale)}
                className={`survey-touch-target rounded-xl border-2 text-xs font-semibold transition-colors ${
                  locale === opt.code
                    ? 'border-mapu-navy bg-mapu-navy text-white'
                    : 'border-mapu-border bg-white text-mapu-navy'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {/* Fieldwork Help Guide */}
        <div className="bg-white rounded-xl border border-mapu-border p-4 space-y-2.5 shadow-xs">
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-mapu-navy">
            <HelpCircle className="w-4 h-4 text-mapu-navy" />
            <span>{t('mobileSurvey.fieldGuideHeading')}</span>
          </div>
          <div className="divide-y divide-mapu-border">
            {HELP_STEPS.map((step) => {
              const isOpen = openHelpId === step.id;
              return (
                <div key={step.id} className="py-2">
                  <button
                    type="button"
                    onClick={() => setOpenHelpId(isOpen ? null : step.id)}
                    className="w-full min-h-[40px] flex items-center justify-between gap-2 text-left text-xs font-semibold text-mapu-navy"
                  >
                    <span>{step.title}</span>
                    {isOpen ? (
                      <ChevronUp className="w-4 h-4 shrink-0 text-mapu-muted" />
                    ) : (
                      <ChevronDown className="w-4 h-4 shrink-0 text-mapu-muted" />
                    )}
                  </button>
                  {isOpen && (
                    <p className="text-xs text-mapu-muted leading-relaxed pt-1 pb-1.5">
                      {step.body}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {/* Sign Out */}
        <button
          type="button"
          onClick={handleSignOut}
          className="survey-touch-target w-full inline-flex items-center justify-center gap-2 rounded-xl border-2 border-mapu-red/40 bg-white px-4 py-3 text-sm font-bold text-mapu-red active:bg-red-50"
        >
          <LogOut className="w-4 h-4" />
          <span>{t('app.signOut')}</span>
        </button>
      </div>
    </SurveyorMobileShell>
  );
}
