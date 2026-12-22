'use client';

import React from 'react';
import { LocaleProvider } from '@/i18n';
import { AuthProvider } from '@/context/AuthContext';
import { GappaProvider } from '@/components/gappa/GappaContext';

export function AppProviders({ children }: { children: React.ReactNode }) {
  return (
    <LocaleProvider>
      <AuthProvider>
        <GappaProvider>{children}</GappaProvider>
      </AuthProvider>
    </LocaleProvider>
  );
}
