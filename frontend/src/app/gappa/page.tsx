'use client';

import { ProtectedShell } from '@/components/ProtectedShell';
import { GappaWorkspacePage } from '@/screens/GappaWorkspacePage';

export default function GappaPage() {
  return (
    <ProtectedShell allowedRoles={['ADMIN', 'RESEARCHER']}>
      <GappaWorkspacePage />
    </ProtectedShell>
  );
}
