'use client';

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  ExternalLink,
  MapPin,
  Plus,
  Shield,
  Trash2,
  UserCheck,
  UserX,
} from 'lucide-react';
import { apiRequest, ApiError } from '../../api/client';
import { useLocale } from '../../i18n';
import type { Booth, Constituency, RoleCode, ScopeSummary, UserAccount, UserSessionItem } from '../../types';
import { ConfirmDialog, SkeletonBlock, SlideOverDrawer, StatusPill } from '../ui/EnterprisePrimitives';

const ALL_ROLES: RoleCode[] = ['ADMIN', 'RESEARCHER', 'COORDINATOR', 'FIELD_WORKER', 'AUDITOR'];

interface AccountDetailDrawerProps {
  user: UserAccount | null;
  onClose: () => void;
  constituencies: Constituency[];
  booths: Booth[];
  onMutated: (msg: string) => Promise<void> | void;
}

export function AccountDetailDrawer({
  user,
  onClose,
  constituencies,
  booths,
  onMutated,
}: AccountDetailDrawerProps) {
  const { t } = useLocale();
  const [scopes, setScopes] = useState<ScopeSummary[]>([]);
  const [loadingScopes, setLoadingScopes] = useState(false);
  const [sessions, setSessions] = useState<UserSessionItem[]>([]);
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [grantRole, setGrantRole] = useState<RoleCode>('FIELD_WORKER');
  const [scopeConstituencyId, setScopeConstituencyId] = useState('');
  const [scopeBoothId, setScopeBoothId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [confirmState, setConfirmState] = useState<{
    title: string;
    description: string;
    confirmLabel: string;
    destructive: boolean;
    action: () => Promise<void>;
  } | null>(null);

  useEffect(() => {
    if (!user) return;
    setError(null);
    setLoadingScopes(true);
    setLoadingSessions(true);
    if (!scopeConstituencyId && constituencies.length > 0) {
      setScopeConstituencyId(constituencies[0].id);
    }
    apiRequest<UserSessionItem[]>(`/users/${user.id}/sessions`)
      .then((res) => setSessions(res))
      .catch(() => setSessions([]))
      .finally(() => setLoadingSessions(false));
    apiRequest<ScopeSummary[]>(`/users/${user.id}/scopes`)
      .then(setScopes)
      .catch(() => setScopes([]))
      .finally(() => setLoadingScopes(false));
  }, [user, constituencies, scopeConstituencyId]);

  const scopedBooths = useMemo(
    () => booths.filter((b) => b.constituency_id === scopeConstituencyId),
    [booths, scopeConstituencyId]
  );

  if (!user) return null;

  const availableRolesToAdd = ALL_ROLES.filter((r) => !user.roles.includes(r));

  const runAction = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Operation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleAssignRole = async (e: React.FormEvent) => {
    e.preventDefault();
    await runAction(async () => {
      await apiRequest(`/users/${user.id}/roles`, {
        method: 'POST',
        body: JSON.stringify({ role_code: grantRole }),
      });
      await onMutated(`Assigned role ${grantRole} to ${user.display_name}.`);
    });
  };

  const handleGrantScope = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scopeConstituencyId) return;
    await runAction(async () => {
      await apiRequest(`/users/${user.id}/scopes`, {
        method: 'POST',
        body: JSON.stringify({
          constituency_id: scopeConstituencyId,
          booth_id: scopeBoothId || null,
        }),
      });
      const updated = await apiRequest<ScopeSummary[]>(`/users/${user.id}/scopes`);
      setScopes(updated);
      setScopeBoothId('');
      await onMutated(`Granted geographic scope to ${user.display_name}.`);
    });
  };

  const requestToggleStatus = () => {
    const isDeactivating = user.status === 'active';
    setConfirmState({
      title: isDeactivating ? t('admin.confirmDeactivateTitle') : 'Activate User Account?',
      description: isDeactivating
        ? t('admin.confirmDeactivateBody')
        : `Activating ${user.email} allows sign-in subject to assigned RBAC roles and scopes.`,
      confirmLabel: isDeactivating ? 'Deactivate & Revoke Sessions' : 'Activate Account',
      destructive: isDeactivating,
      action: async () => {
        const verb = isDeactivating ? 'deactivate' : 'activate';
        await apiRequest(`/users/${user.id}/${verb}`, { method: 'POST' });
        await onMutated(`Account ${verb}d.`);
      },
    });
  };

  const requestRevokeRole = (role: RoleCode) => {
    setConfirmState({
      title: t('admin.confirmRevokeTitle'),
      description: `Revoke role ${role} from ${user.display_name} (${user.email})?`,
      confirmLabel: `Revoke ${role}`,
      destructive: true,
      action: async () => {
        await apiRequest(`/users/${user.id}/roles/${role}`, { method: 'DELETE' });
        await onMutated(`Revoked role ${role}.`);
      },
    });
  };

  const requestRevokeScope = (scope: ScopeSummary) => {
    setConfirmState({
      title: t('admin.confirmRevokeTitle'),
      description: `Remove this geographic scope grant from ${user.display_name}?`,
      confirmLabel: 'Revoke Scope',
      destructive: true,
      action: async () => {
        await apiRequest(`/users/${user.id}/scopes/${scope.id}`, { method: 'DELETE' });
        setScopes((prev) => prev.filter((s) => s.id !== scope.id));
        await onMutated('Geographic scope revoked.');
      },
    });
  };

  return (
    <>
      <SlideOverDrawer
        open={Boolean(user)}
        onClose={onClose}
        title={user.display_name}
        subtitle={user.email}
        widthClass="max-w-lg"
      >
        <div className="space-y-6">
          {error && (
            <div role="alert" className="rounded-md border border-mapu-red/30 bg-red-50 p-3 text-xs text-mapu-red">
              {error}
            </div>
          )}

          {/* Identity & Lifecycle Card */}
          <div className="rounded-lg border border-mapu-border bg-mapu-canvas/60 p-4 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-mapu-navy text-mapu-gold font-mono text-sm font-bold flex items-center justify-center uppercase">
                  {user.display_name.slice(0, 2)}
                </div>
                <div>
                  <StatusPill
                    label={user.status}
                    tone={user.status === 'active' ? 'emerald' : 'slate'}
                  />
                  <div className="text-[11px] font-mono text-mapu-muted mt-1">
                    ID: {user.id.slice(0, 8)}…
                  </div>
                </div>
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={requestToggleStatus}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
                  user.status === 'active'
                    ? 'border border-mapu-red/30 bg-white text-mapu-red hover:bg-red-50'
                    : 'bg-mapu-navy text-white hover:bg-mapu-secondary'
                }`}
              >
                {user.status === 'active' ? (
                  <>
                    <UserX className="w-3.5 h-3.5" />
                    <span>Deactivate</span>
                  </>
                ) : (
                  <>
                    <UserCheck className="w-3.5 h-3.5" />
                    <span>Activate</span>
                  </>
                )}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2 pt-2 border-t border-mapu-border text-[11px]">
              <div>
                <span className="text-mapu-muted">Created:</span>{' '}
                <span className="font-mono text-mapu-text">
                  {new Date(user.created_at).toLocaleDateString()}
                </span>
              </div>
              <div>
                <span className="text-mapu-muted">Updated:</span>{' '}
                <span className="font-mono text-mapu-text">
                  {new Date(user.updated_at).toLocaleDateString()}
                </span>
              </div>
            </div>
          </div>

          {/* Roles Management */}
          <section className="space-y-3">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-mapu-navy">
              <Shield className="w-3.5 h-3.5" />
              <span>RBAC Role Assignments ({user.roles.length})</span>
            </div>

            <div className="flex flex-wrap gap-2">
              {user.roles.length === 0 ? (
                <span className="text-xs text-mapu-muted">No roles assigned.</span>
              ) : (
                user.roles.map((r) => (
                  <span
                    key={r}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-mapu-tint border border-mapu-navy/15 text-mapu-navy font-mono text-xs font-semibold"
                  >
                    <span>{r}</span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => requestRevokeRole(r)}
                      title={`Revoke ${r}`}
                      className="text-mapu-muted hover:text-mapu-red"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </span>
                ))
              )}
            </div>

            {availableRolesToAdd.length > 0 && (
              <form onSubmit={handleAssignRole} className="flex gap-2">
                <select
                  value={availableRolesToAdd.includes(grantRole) ? grantRole : availableRolesToAdd[0]}
                  onChange={(e) => setGrantRole(e.target.value as RoleCode)}
                  className="flex-1 rounded-md border border-mapu-border bg-white px-2.5 py-1.5 text-xs"
                >
                  {availableRolesToAdd.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Assign</span>
                </button>
              </form>
            )}
          </section>

          {/* Geographic Scope Hierarchy */}
          <section className="space-y-3 pt-4 border-t border-mapu-border">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-mapu-navy">
              <MapPin className="w-3.5 h-3.5" />
              <span>Geographic Permission Scopes ({scopes.length})</span>
            </div>

            {loadingScopes ? (
              <div className="space-y-2">
                <SkeletonBlock className="h-9 w-full" />
                <SkeletonBlock className="h-9 w-full" />
              </div>
            ) : scopes.length === 0 ? (
              <div className="rounded-md border border-dashed border-mapu-border p-3 text-xs text-mapu-muted">
                No active geographic scopes granted (strict deny-by-default).
              </div>
            ) : (
              <ul className="space-y-2">
                {scopes.map((s) => {
                  const c = constituencies.find((x) => x.id === s.constituency_id);
                  const b = booths.find((x) => x.id === s.booth_id);
                  return (
                    <li
                      key={s.id}
                      className="flex items-center justify-between gap-2 rounded-md border border-mapu-border bg-white px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <div className="font-mono font-semibold text-mapu-navy truncate">
                          {c ? `${c.code} — ${c.name}` : s.constituency_id}
                        </div>
                        <div className="text-[11px] text-mapu-muted truncate">
                          {b ? `Booth ${b.code}: ${b.display_name}` : 'Full constituency scope (all booths)'}
                        </div>
                      </div>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => requestRevokeScope(s)}
                        className="text-xs font-semibold text-mapu-red hover:underline shrink-0"
                      >
                        Revoke
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}

            <form onSubmit={handleGrantScope} className="space-y-2 bg-mapu-canvas/70 rounded-lg border border-mapu-border p-3">
              <div className="text-[11px] font-semibold text-mapu-navy">Grant New Scope</div>
              <select
                value={scopeConstituencyId}
                onChange={(e) => {
                  setScopeConstituencyId(e.target.value);
                  setScopeBoothId('');
                }}
                className="w-full rounded-md border border-mapu-border bg-white px-2.5 py-1.5 text-xs"
              >
                {constituencies.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name}
                  </option>
                ))}
              </select>
              <select
                value={scopeBoothId}
                onChange={(e) => setScopeBoothId(e.target.value)}
                className="w-full rounded-md border border-mapu-border bg-white px-2.5 py-1.5 text-xs"
              >
                <option value="">All booths in constituency</option>
                {scopedBooths.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.display_name}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={busy || !scopeConstituencyId}
                className="w-full py-1.5 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary disabled:opacity-50"
              >
                Grant Geographic Scope
              </button>
            </form>
          </section>

          {/* Real Per-Session Management (PostgreSQL-backed) */}
          <section className="pt-4 border-t border-mapu-border space-y-3">
            <div className="flex items-center justify-between">
              <div className="text-xs font-bold uppercase tracking-wider text-mapu-navy">
                {t('admin.sessionsTab')} ({sessions.filter((s) => s.is_active).length} active)
              </div>
              <Link
                href="/governance"
                onClick={onClose}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-mapu-navy hover:underline"
              >
                <span>Audit Trail</span>
                <ExternalLink className="w-3 h-3" />
              </Link>
            </div>
            {loadingSessions ? (
              <SkeletonBlock className="h-12 w-full" />
            ) : sessions.length === 0 ? (
              <div className="rounded-md border border-dashed border-mapu-border p-3 text-xs text-mapu-muted">
                No recorded server sessions for this account.
              </div>
            ) : (
              <ul className="space-y-1.5 max-h-48 overflow-y-auto">
                {sessions.slice(0, 8).map((s) => (
                  <li
                    key={s.id}
                    className="flex items-center justify-between gap-2 rounded-md border border-mapu-border bg-white px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span className="font-semibold text-mapu-navy truncate">
                          {s.device_label}
                        </span>
                        {s.is_current && <StatusPill label="Current" tone="navy" showDot={false} />}
                        <StatusPill
                          label={s.is_active ? 'Active' : 'Revoked'}
                          tone={s.is_active ? 'emerald' : 'slate'}
                        />
                      </div>
                      <div className="font-mono text-[10px] text-mapu-muted mt-0.5">
                        Last seen: {new Date(s.last_seen_at).toLocaleString()}
                      </div>
                    </div>
                    {s.is_active && !s.is_current && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          setConfirmState({
                            title: 'Revoke User Session',
                            description: `Immediately invalidate this session for ${user.email}?`,
                            confirmLabel: 'Revoke Session',
                            destructive: true,
                            action: async () => {
                              await apiRequest(`/users/${user.id}/sessions/${s.id}`, {
                                method: 'DELETE',
                              });
                              const updated = await apiRequest<UserSessionItem[]>(
                                `/users/${user.id}/sessions`
                              );
                              setSessions(updated);
                              await onMutated('Session revoked and logged in audit trail.');
                            },
                          })
                        }
                        className="text-xs font-semibold text-mapu-red hover:underline shrink-0"
                      >
                        Revoke
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </SlideOverDrawer>

      <ConfirmDialog
        open={Boolean(confirmState)}
        title={confirmState?.title || ''}
        description={confirmState?.description || ''}
        confirmLabel={confirmState?.confirmLabel || 'Confirm'}
        destructive={confirmState?.destructive}
        busy={busy}
        onCancel={() => setConfirmState(null)}
        onConfirm={async () => {
          if (!confirmState) return;
          const fn = confirmState.action;
          setConfirmState(null);
          await runAction(fn);
        }}
      />
    </>
  );
}
