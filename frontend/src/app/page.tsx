'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/context/AuthContext';
import { useLocale } from '@/i18n';
import { getDefaultRouteForRoles } from '@/screens/LoginPage';

export default function HomePage() {
  const { user, mfaRequired, loading } = useAuth();
  const { t } = useLocale();
  const router = useRouter();

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace('/portal');
    } else if (mfaRequired) {
      router.replace('/mfa');
    } else {
      router.replace(getDefaultRouteForRoles(user.roles));
    }
  }, [loading, user, mfaRequired, router]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-mapu-canvas text-sm text-mapu-muted">
      {t('app.loading')}
    </div>
  );
}
