'use client';

import Link from 'next/link';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLocale } from '../i18n';
import { getDefaultRouteForRoles } from './LoginPage';

export function UnauthorizedPage() {
  const { user } = useAuth();
  const { t } = useLocale();
  const target = user ? getDefaultRouteForRoles(user.roles) : '/portal';

  return (
    <div className="max-w-lg mx-auto py-12">
      <div className="bg-white rounded-lg border border-mapu-border p-8 text-center space-y-4 shadow-sm">
        <div className="w-12 h-12 mx-auto rounded-full bg-red-50 border border-mapu-red/20 text-mapu-red flex items-center justify-center">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <h1 className="text-xl font-bold text-mapu-navy">{t('unauthorized.heading')}</h1>
        <p className="text-sm text-mapu-muted leading-relaxed">{t('unauthorized.body')}</p>
        <div className="pt-2">
          <Link
            href={target}
            className="inline-flex items-center justify-center px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
          >
            {t('unauthorized.return')}
          </Link>
        </div>
      </div>
    </div>
  );
}
