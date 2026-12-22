export type SupportedLocale = 'en' | 'kok' | 'hi';

const INTL_MAP: Record<SupportedLocale, string> = {
  en: 'en-IN',
  kok: 'kok-IN',
  hi: 'hi-IN',
};

export function formatLocaleNumber(value: number, locale: SupportedLocale): string {
  try {
    return new Intl.NumberFormat(INTL_MAP[locale]).format(value);
  } catch {
    return value.toLocaleString();
  }
}

export function formatLocaleDateTime(iso: string, locale: SupportedLocale): string {
  try {
    return new Intl.DateTimeFormat(INTL_MAP[locale], {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(iso));
  } catch {
    return new Date(iso).toLocaleString();
  }
}
