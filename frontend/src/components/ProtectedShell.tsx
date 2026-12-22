'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import { useLocale } from '@/i18n';
import { Layout } from '@/components/Layout';
import { UnauthorizedPage } from '@/screens/UnauthorizedPage';
import type { RoleCode } from '@/types';

export function ProtectedShell({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: RoleCode[];
}) {
  const { user, mfaRequired, loading } = useAuth();
  const { t } = useLocale();
  const router = useRouter();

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
      <div className="min-h-screen flex items-center justify-center text-sm text-mapu-muted bg-mapu-canvas">
        {t('app.loading')}
      </div>
    );
  }

  if (allowedRoles && !user.roles.some((r) => allowedRoles.includes(r))) {
    return (
      <Layout>
        <UnauthorizedPage />
      </Layout>
    );
  }

  return <Layout>{children}</Layout>;
}
