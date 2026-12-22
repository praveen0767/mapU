import { Suspense } from 'react';
import { LoginPage } from '@/screens/LoginPage';

export default function LoginRoute() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen flex items-center justify-center bg-mapu-canvas text-sm text-mapu-muted">
          Loading...
        </div>
      }
    >
      <LoginPage />
    </Suspense>
  );
}
