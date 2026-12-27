import type { SurveyPhaseDetail } from '../types';

/**
 * Keep only active phases where the surveyor's membership (when listed) is active.
 */
export function filterActiveSurveyorPhases(
  phases: SurveyPhaseDetail[],
  currentUserId?: string | null
): SurveyPhaseDetail[] {
  return phases.filter((phase) => {
    if (phase.status !== 'active') return false;
    if (!currentUserId || !Array.isArray(phase.surveyors) || phase.surveyors.length === 0) {
      return true;
    }
    const me = phase.surveyors.find((s) => s.field_worker_id === currentUserId);
    return me ? me.status === 'active' : true;
  });
}

/**
 * Keep the currently selected phase ID if still active, otherwise default to the first active phase.
 */
export function resolveSelectedPhaseId(
  activePhases: SurveyPhaseDetail[],
  currentSelectedId: string | null
): string | null {
  if (activePhases.length === 0) return null;
  if (currentSelectedId && activePhases.some((p) => p.id === currentSelectedId)) {
    return currentSelectedId;
  }
  return activePhases[0].id;
}

/**
 * Build clear, backend-grounded empty search feedback using the effective authorized booth codes
 * returned by /me/booths (derived from backend get_authorized_booth_ids()).
 */
export function formatEmptySearchMessage(
  authorizedBoothCodes: string[],
  scopeLoaded: boolean
): string {
  if (!scopeLoaded) {
    return 'No matching voter was found in your authorized booths. Check the spelling or booth assignment.';
  }
  if (authorizedBoothCodes.length === 0) {
    return 'No polling booths are currently authorized for your account. Contact your coordinator.';
  }
  return `No matching voter was found in your authorized booths: ${authorizedBoothCodes.join(', ')}. Check the spelling or booth assignment.`;
}
