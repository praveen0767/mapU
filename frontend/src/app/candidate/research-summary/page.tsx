'use client';

import { CandidateShell } from '@/components/CandidateShell';
import { CandidateResearchSummaryPage } from '@/screens/CandidateResearchSummaryPage';

export default function CandidateResearchSummaryRoute() {
  return (
    <CandidateShell>
      <CandidateResearchSummaryPage />
    </CandidateShell>
  );
}
