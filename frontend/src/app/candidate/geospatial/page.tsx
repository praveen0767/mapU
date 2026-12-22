'use client';

import { CandidateShell } from '@/components/CandidateShell';
import { CandidateGeospatialPage } from '@/screens/CandidateGeospatialPage';

export default function CandidateGeospatialRoute() {
  return (
    <CandidateShell>
      <CandidateGeospatialPage />
    </CandidateShell>
  );
}
