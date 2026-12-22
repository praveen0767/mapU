'use client';

import React, { useState } from 'react';
import { Lock, LogOut, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';

export function PasswordChangeGate() {
  const { user, refreshSession, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!user?.must_change_password) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 10) {
      setError('New password must be at least 10 characters long.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('New password and confirmation do not match.');
      return;
    }
    if (newPassword === currentPassword) {
      setError('New password must differ from your temporary password.');
      return;
    }
    setSubmitting(true);
    try {
      await apiRequest('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      await refreshSession();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[100dvh] bg-mapu-canvas flex flex-col justify-center px-4 py-8">
      <div className="w-full max-w-[420px] mx-auto bg-white rounded-xl border border-mapu-border shadow-card p-6 space-y-5">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-full bg-amber-50 border border-amber-200 flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5 text-mapu-navy" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-mapu-navy">Change Temporary Password</h1>
            <p className="text-xs text-mapu-muted mt-0.5 leading-relaxed">
              Signed in as <span className="font-semibold text-mapu-navy">{user.display_name}</span>.
              You must set a personal password before accessing booth assignments or surveys.
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-mapu-red/30 bg-red-50 px-3.5 py-2.5 text-xs text-mapu-red"
          >
            <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="pw-current" className="block text-xs font-semibold text-mapu-text mb-1">
              Temporary Password
            </label>
            <input
              id="pw-current"
              type="password"
              autoComplete="current-password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="h-11 w-full rounded-lg border border-mapu-border px-3.5 text-sm focus:border-mapu-navy focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="pw-new" className="block text-xs font-semibold text-mapu-text mb-1">
              New Password (minimum 10 characters)
            </label>
            <input
              id="pw-new"
              type="password"
              autoComplete="new-password"
              required
              minLength={10}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="h-11 w-full rounded-lg border border-mapu-border px-3.5 text-sm focus:border-mapu-navy focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="pw-confirm" className="block text-xs font-semibold text-mapu-text mb-1">
              Confirm New Password
            </label>
            <input
              id="pw-confirm"
              type="password"
              autoComplete="new-password"
              required
              minLength={10}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="h-11 w-full rounded-lg border border-mapu-border px-3.5 text-sm focus:border-mapu-navy focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full h-11 rounded-lg bg-mapu-navy text-white text-sm font-semibold flex items-center justify-center gap-2 hover:bg-mapu-secondary disabled:opacity-50"
          >
            <Lock className="w-4 h-4" />
            <span>{submitting ? 'Updating Password…' : 'Set Personal Password & Continue'}</span>
          </button>
        </form>

        <button
          type="button"
          onClick={() => logout()}
          className="w-full h-9 rounded-lg border border-mapu-border text-xs font-semibold text-mapu-muted hover:text-mapu-navy flex items-center justify-center gap-1.5"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>Sign out</span>
        </button>
      </div>
    </div>
  );
}
