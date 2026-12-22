'use client';

import { ProtectedShell } from '@/components/ProtectedShell';
import { ResearchSummariesPage } from '@/screens/ResearchSummariesPage';

export default function ResearcherSummariesRoute() {
  return (
    <ProtectedShell allowedRoles={['RESEARCHER', 'ADMIN']}>
      <ResearchSummariesPage />
    </ProtectedShell>
  );
}
