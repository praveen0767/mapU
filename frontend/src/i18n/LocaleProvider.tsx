'use client';

import React, { createContext, useCallback, useEffect, useState } from 'react';
import { en, type TranslationKey } from './locales/en';
import { hi } from './locales/hi';
import { kok } from './locales/kok';
import type { SupportedLocale } from './formatters';

export const LOCALE_STORAGE_KEY = 'mapu_locale';

export const LOCALE_OPTIONS: Array<{ code: SupportedLocale; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'kok', label: 'कोंकणी' },
  { code: 'hi', label: 'हिन्दी' },
];

const DICTIONARIES: Record<SupportedLocale, Record<TranslationKey, string>> = {
  en,
  kok,
  hi,
};

function readInitialLocale(): SupportedLocale {
  try {
    const stored = localStorage.getItem(LOCALE_STORAGE_KEY);
    if (stored === 'en' || stored === 'kok' || stored === 'hi') {
      return stored;
    }
  } catch {
    // ignore storage errors
  }
  return 'en';
}

export interface LocaleContextValue {
  locale: SupportedLocale;
  setLocale: (next: SupportedLocale) => void;
  t: (key: TranslationKey) => string;
}

export const LocaleContext = createContext<LocaleContextValue | undefined>(undefined);

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<SupportedLocale>('en');

  useEffect(() => {
    const stored = readInitialLocale();
    if (stored !== 'en') {
      setLocaleState(stored);
    }
  }, []);

  useEffect(() => {
    if (typeof document === 'undefined') return;
    document.documentElement.lang = locale;
    document.documentElement.classList.toggle('font-indic', locale === 'kok' || locale === 'hi');
    try {
      localStorage.setItem(LOCALE_STORAGE_KEY, locale);
    } catch {
      // ignore storage errors
    }
  }, [locale]);

  const setLocale = useCallback((next: SupportedLocale) => {
    if (next === 'en' || next === 'kok' || next === 'hi') {
      setLocaleState(next);
    }
  }, []);

  const t = useCallback(
    (key: TranslationKey): string => {
      return DICTIONARIES[locale][key] || en[key];
    },
    [locale]
  );

  return (
    <LocaleContext.Provider value={{ locale, setLocale, t }}>{children}</LocaleContext.Provider>
  );
}
