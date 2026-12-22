'use client';

import React, { useMemo, useState } from 'react';
import { Check, CheckCircle2, Eye, EyeOff, Lock, MapPin, Shield, UserPlus } from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { useLocale } from '../../i18n';
import type { Booth, Constituency, RoleCode, UserAccount } from '../../types';
import { SlideOverDrawer, StatusPill } from '../ui/EnterprisePrimitives';

const ROLE_META: Array<{ code: RoleCode; title: string; summary: string }> = [
  {
    code: 'ADMIN',
    title: 'Administrator',
    summary: 'User lifecycle, RBAC scopes, booth registry governance, and system telemetry.',
  },
  {
    code: 'RESEARCHER',
    title: 'Political Researcher',
    summary: 'Questionnaire authoring/publication, Intelligence, Geospatial, GAPPA, and XLSX exports.',
  },
  {
    code: 'COORDINATOR',
    title: 'Coordinator',
    summary: 'Booth-scoped household reference generation, worker assignment, and field progress.',
  },
  {
    code: 'FIELD_WORKER',
    title: 'Surveyor / Field Worker',
    summary: 'Assigned booth references, voluntary consent gate, Visit 1/2 drafts, and submissions.',
  },
  {
    code: 'AUDITOR',
    title: 'Auditor (Read-Only)',
    summary: 'Metadata-only audit logs, operational metrics, and lifecycle oversight with zero writes.',
  },
];

interface CreateAccountWizardProps {
  open: boolean;
  onClose: () => void;
  constituencies: Constituency[];
  booths: Booth[];
  onCreated: (user: UserAccount) => Promise<void> | void;
}

export function CreateAccountWizard({
  open,
  onClose,
  constituencies,
  booths,
  onCreated,
}: CreateAccountWizardProps) {
  const { t } = useLocale();
  const [step, setStep] = useState<1 | 2 | 3 | 4 | 5>(1);
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [selectedRoles, setSelectedRoles] = useState<RoleCode[]>(['FIELD_WORKER']);
  const [constituencyId, setConstituencyId] = useState('');
  const [boothId, setBoothId] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const scopedBooths = useMemo(
    () => booths.filter((b) => b.constituency_id === constituencyId),
    [booths, constituencyId]
  );

  const resetAndClose = () => {
    setStep(1);
    setDisplayName('');
    setEmail('');
    setSelectedRoles(['FIELD_WORKER']);
    setConstituencyId('');
    setBoothId('');
    setPassword('');
    setShowPassword(false);
    setError(null);
    onClose();
  };

  const toggleRole = (role: RoleCode) => {
    setSelectedRoles((prev) =>
      prev.includes(role) ? prev.filter((r) => r !== role) : [...prev, role]
    );
  };

  const passwordStrength = useMemo(() => {
    let score = 0;
    if (password.length >= 10) score++;
    if (/[A-Z]/.test(password) && /[a-z]/.test(password)) score++;
    if (/\d/.test(password)) score++;
    if (/[^A-Za-z0-9]/.test(password)) score++;
    return score;
  }, [password]);

  const canProceed = () => {
    if (step === 1) return displayName.trim().length >= 2 && email.includes('@');
    if (step === 2) return selectedRoles.length >= 1;
    if (step === 3) return true; // deny-by-default allowed if no scope chosen yet
    if (step === 4) return password.length >= 10;
    return true;
  };

  const handleCreate = async () => {
    setSubmitting(true);
    setError(null);
    try {
      const created = await apiRequest<UserAccount>('/users', {
        method: 'POST',
        body: JSON.stringify({
          email: email.trim(),
          display_name: displayName.trim(),
          password,
          status: 'active',
        }),
      });

      for (const role_code of selectedRoles) {
        await apiRequest(`/users/${created.id}/roles`, {
          method: 'POST',
          body: JSON.stringify({ role_code }),
        });
      }

      if (constituencyId) {
        await apiRequest(`/users/${created.id}/scopes`, {
          method: 'POST',
          body: JSON.stringify({
            constituency_id: constituencyId,
            booth_id: boothId || null,
          }),
        });
      }

      // Immediately clear raw password from React state before notifying parent
      setPassword('');
      await onCreated(created);
      resetAndClose();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Account provisioning failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const selectedConstituency = constituencies.find((c) => c.id === constituencyId);
  const selectedBooth = booths.find((b) => b.id === boothId);

  const steps = [
    { num: 1, label: 'Identity' },
    { num: 2, label: 'Role' },
    { num: 3, label: 'Scope' },
    { num: 4, label: 'Security' },
    { num: 5, label: 'Review' },
  ] as const;

  return (
    <SlideOverDrawer
      open={open}
      onClose={resetAndClose}
      title={t('admin.createAccountTitle')}
      subtitle="Provision an authorised mapU account with explicit RBAC and geographic scope"
      widthClass="max-w-xl"
      footer={
        <div className="w-full flex items-center justify-between">
          <button
            type="button"
            disabled={submitting}
            onClick={() => (step === 1 ? resetAndClose() : setStep((s) => (s - 1) as 1 | 2 | 3 | 4 | 5))}
            className="px-3.5 py-2 rounded-md border border-mapu-border bg-white text-xs font-semibold text-mapu-text hover:bg-mapu-canvas"
          >
            {step === 1 ? t('common.cancel') : 'Back'}
          </button>
          {step < 5 ? (
            <button
              type="button"
              disabled={!canProceed()}
              onClick={() => setStep((s) => (s + 1) as 1 | 2 | 3 | 4 | 5)}
              className="px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-40"
            >
              Continue
            </button>
          ) : (
            <button
              type="button"
              disabled={submitting}
              onClick={handleCreate}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50"
            >
              <UserPlus className="w-3.5 h-3.5" />
              <span>{submitting ? 'Provisioning...' : 'Create Account'}</span>
            </button>
          )}
        </div>
      }
    >
      <div className="space-y-6">
        {/* Stepper Indicator */}
        <ol className="flex items-center justify-between gap-1 pb-4 border-b border-mapu-border">
          {steps.map((s) => {
            const done = step > s.num;
            const current = step === s.num;
            return (
              <li key={s.num} className="flex items-center gap-1.5 min-w-0">
                <span
                  className={`w-6 h-6 rounded-full text-[11px] font-mono font-bold flex items-center justify-center shrink-0 ${
                    done
                      ? 'bg-emerald-600 text-white'
                      : current
                        ? 'bg-mapu-navy text-white ring-2 ring-mapu-navy/20'
                        : 'bg-mapu-surface text-mapu-muted'
                  }`}
                >
                  {done ? <Check className="w-3.5 h-3.5" /> : s.num}
                </span>
                <span
                  className={`text-[11px] font-semibold hidden sm:inline truncate ${
                    current ? 'text-mapu-navy' : 'text-mapu-muted'
                  }`}
                >
                  {s.label}
                </span>
              </li>
            );
          })}
        </ol>

        {error && (
          <div role="alert" className="rounded-md border border-mapu-red/30 bg-red-50 p-3 text-xs text-mapu-red">
            {error}
          </div>
        )}

        {/* Step 1: Account Identity */}
        {step === 1 && (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-mapu-text">Display Name</label>
              <input
                type="text"
                autoFocus
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Mandrem Booth Coordinator"
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm focus:border-mapu-navy focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-mapu-text">
                Institutional Email Address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@mapu.synthetic.invalid"
                className="mt-1.5 w-full rounded-md border border-mapu-border px-3 py-2 text-sm font-mono focus:border-mapu-navy focus:outline-none"
              />
              <p className="mt-1 text-[11px] text-mapu-muted">
                Local development accounts should use synthetic `.invalid` addresses only.
              </p>
            </div>
          </div>
        )}

        {/* Step 2: Approved Role Assignment */}
        {step === 2 && (
          <div className="space-y-3">
            <div className="text-xs text-mapu-muted">
              Select one or more approved five-role RBAC assignments.
            </div>
            <div className="space-y-2">
              {ROLE_META.map((role) => {
                const active = selectedRoles.includes(role.code);
                return (
                  <button
                    key={role.code}
                    type="button"
                    onClick={() => toggleRole(role.code)}
                    className={`w-full text-left p-3.5 rounded-lg border transition-colors flex items-start justify-between gap-3 ${
                      active
                        ? 'border-mapu-navy bg-mapu-tint/60 ring-1 ring-mapu-navy'
                        : 'border-mapu-border bg-white hover:border-mapu-navy/50'
                    }`}
                  >
                    <div className="space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-mapu-navy">{role.title}</span>
                        <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-white border border-mapu-border text-mapu-navy">
                          {role.code}
                        </span>
                      </div>
                      <p className="text-[11px] text-mapu-muted leading-relaxed">{role.summary}</p>
                    </div>
                    <span
                      className={`w-4 h-4 rounded border mt-0.5 flex items-center justify-center shrink-0 ${
                        active ? 'bg-mapu-navy border-mapu-navy text-white' : 'border-mapu-border bg-white'
                      }`}
                    >
                      {active && <Check className="w-3 h-3" />}
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="rounded-md bg-mapu-gold-container border border-mapu-gold/60 p-3 text-[11px] text-mapu-gold-text">
              {t('admin.cadreProposedNote')}
            </div>
          </div>
        )}

        {/* Step 3: Geographic Permission Scope */}
        {step === 3 && (
          <div className="space-y-4">
            <div className="rounded-md bg-mapu-canvas border border-mapu-border p-3 text-xs text-mapu-muted flex items-start gap-2">
              <MapPin className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
              <span>
                Geographic permissions follow strict deny-by-default isolation. Assign a
                constituency or individual booth scope below, or leave blank to grant later.
              </span>
            </div>
            <div>
              <label className="block text-xs font-semibold text-mapu-text">
                {t('common.constituency')}
              </label>
              <select
                value={constituencyId}
                onChange={(e) => {
                  setConstituencyId(e.target.value);
                  setBoothId('');
                }}
                className="mt-1.5 w-full rounded-md border border-mapu-border bg-white px-3 py-2 text-xs"
              >
                <option value="">No initial geographic scope (deny-by-default)</option>
                {constituencies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </select>
            </div>
            {constituencyId && (
              <div>
                <label className="block text-xs font-semibold text-mapu-text">
                  {t('common.booth')}
                </label>
                <select
                  value={boothId}
                  onChange={(e) => setBoothId(e.target.value)}
                  className="mt-1.5 w-full rounded-md border border-mapu-border bg-white px-3 py-2 text-xs"
                >
                  <option value="">All authorised booths in constituency ({scopedBooths.length})</option>
                  {scopedBooths.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.code} — {b.display_name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>
        )}

        {/* Step 4: Security & Initial Password */}
        {step === 4 && (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-mapu-text">
                Initial Temporary Password (min 10 characters)
              </label>
              <div className="relative mt-1.5">
                <input
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  required
                  minLength={10}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter a strong initial password..."
                  className="w-full rounded-md border border-mapu-border px-3 py-2 pr-10 text-sm focus:border-mapu-navy focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label="Toggle password visibility"
                  className="absolute inset-y-0 right-0 px-3 text-mapu-muted hover:text-mapu-navy"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <div className="mt-2 flex items-center gap-1.5">
                {[1, 2, 3, 4].map((n) => (
                  <span
                    key={n}
                    className={`h-1 flex-1 rounded-full ${
                      passwordStrength >= n
                        ? passwordStrength >= 3
                          ? 'bg-emerald-500'
                          : 'bg-mapu-gold'
                        : 'bg-mapu-border'
                    }`}
                  />
                ))}
              </div>
            </div>

            <div className="rounded-md bg-mapu-canvas border border-mapu-border p-3.5 space-y-1.5 text-xs text-mapu-muted">
              <div className="flex items-center gap-1.5 font-semibold text-mapu-navy">
                <Lock className="w-3.5 h-3.5" />
                <span>Argon2id &amp; MFA Security Policy</span>
              </div>
              <p className="leading-relaxed">
                Passwords are hashed server-side using Argon2id and never stored or logged in the
                browser. Users can enroll TOTP MFA via the authenticated security workflow.
              </p>
            </div>
          </div>
        )}

        {/* Step 5: Review & Create */}
        {step === 5 && (
          <div className="space-y-4">
            <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 divide-y divide-mapu-border text-xs">
              <div className="p-3.5 flex items-center justify-between gap-3">
                <span className="text-mapu-muted">Account Identity</span>
                <div className="text-right">
                  <div className="font-semibold text-mapu-navy">{displayName}</div>
                  <div className="font-mono text-[11px] text-mapu-muted">{email}</div>
                </div>
              </div>
              <div className="p-3.5 flex items-center justify-between gap-3">
                <span className="text-mapu-muted">Assigned Roles</span>
                <div className="flex flex-wrap justify-end gap-1">
                  {selectedRoles.map((r) => (
                    <StatusPill key={r} label={r} tone="navy" showDot={false} />
                  ))}
                </div>
              </div>
              <div className="p-3.5 flex items-center justify-between gap-3">
                <span className="text-mapu-muted">Geographic Scope</span>
                <span className="font-mono text-mapu-navy font-semibold">
                  {selectedConstituency
                    ? selectedBooth
                      ? `${selectedConstituency.code} · ${selectedBooth.code}`
                      : `${selectedConstituency.code} (All booths)`
                    : 'None (deny-by-default)'}
                </span>
              </div>
              <div className="p-3.5 flex items-center justify-between gap-3">
                <span className="text-mapu-muted">Credential Handling</span>
                <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  Argon2id server-side hash
                </span>
              </div>
            </div>
            <div className="flex items-start gap-2 text-[11px] text-mapu-muted">
              <Shield className="w-4 h-4 text-mapu-navy shrink-0 mt-0.5" />
              <span>
                Creating this account generates an immutable audit event in PostgreSQL.
              </span>
            </div>
          </div>
        )}
      </div>
    </SlideOverDrawer>
  );
}
