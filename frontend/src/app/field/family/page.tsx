import { Suspense } from 'react';
import { FamilySurveyPage } from '@/screens/FamilySurveyPage';

export default function FamilySurveyRoute() {
  return (
    <Suspense fallback={<div className="p-4 text-sm text-slate-500">Loading family survey…</div>}>
      <FamilySurveyPage />
    </Suspense>
  );
}
