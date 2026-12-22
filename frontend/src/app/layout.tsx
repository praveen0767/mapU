import type { Metadata, Viewport } from 'next';
import React from 'react';
import './globals.css';
import { AppProviders } from './providers';

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  interactiveWidget: 'resizes-content',
  themeColor: '#0B1F49',
};

export const metadata: Metadata = {
  title: 'mapU — Election Intelligence & Survey Operations',
  description:
    'Institutional election intelligence, field survey operations, verified geospatial analytics, and evidence-based reporting platform.',
  icons: {
    icon: '/logo.png',
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="bg-mapu-canvas text-mapu-text antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
