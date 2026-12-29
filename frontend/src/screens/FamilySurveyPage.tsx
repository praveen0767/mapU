'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Camera,
  CheckCircle2,
  CloudOff,
  Loader2,
  RefreshCw,
  Save,
  Search,
  Send,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-react';
import { apiRequest, ApiError } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { SurveyorMobileShell } from '../components/surveyor/SurveyorMobileShell';
import { ActivePhasePanel } from '../components/family/ActivePhasePanel';
import { FamilyMappingPanel } from '../components/family/FamilyMappingPanel';
import {
  filterActiveSurveyorPhases,
  formatEmptySearchMessage,
  resolveSelectedPhaseId,
} from '../lib/phaseScope';
import {
  getPendingFamilySubmission,
  removePendingFamilySubmission,
  savePendingFamilySubmission,
} from '../lib/offlineQueue';
import type {
  ColourGrade,
  ElectorSearchItem,
  FamilyFeedback,
  FamilyMapCandidate,
  FamilyMemberInput,
  FamilyAnswerInput,
  Question,
  FamilySurveyDetail,
  FamilySurveySummary,
  HouseholdSuggestion,
  SharedBoothIssues,
  SurveyPhaseDetail,
  VisitEvidencePhoto,
} from '../types';

const FAMILY_CONNECTIONS = [
  'Self',
  'Spouse',
  'Parent',
  'Child',
  'Brother / Sister',
  'Other',
  'Not specified',
] as const;

const SHARED_BOOTH_ISSUE_OPTIONS = [
  'Roads',
  'Water supply',
  'Electricity',
  'Drainage',
  'Public transportation',
  'Healthcare',
  'Sanitation',
  'Other',
] as const;

const PERSONAL_ISSUE_CATEGORIES = [
  'Employment / Livelihood',
  'Housing / Ration',
  'Pension / Welfare',
  'Healthcare',
  'Education',
  'Documents / Certificates',
  'Other',
] as const;

const COLOUR_OPTIONS: Array<{
  value: ColourGrade;
  label: string;
  activeClass: string;
}> = [
  {
    value: 'green',
    label: 'Green · No follow-up',
    activeClass: 'bg-emerald-600 text-white border-emerald-700 shadow-xs',
  },
  {
    value: 'yellow',
    label: 'Yellow · Follow-up requested',
    activeClass: 'bg-amber-500 text-white border-amber-600 shadow-xs',
  },
  {
    value: 'red',
    label: 'Red · Urgent issue',
    activeClass: 'bg-rose-600 text-white border-rose-700 shadow-xs',
  },
  {
    value: 'not_recorded',
    label: 'Not recorded',
    activeClass: 'bg-slate-700 text-white border-slate-800 shadow-xs',
  },
];

const FOLLOW_UP_PRIORITIES = ['Not specified', 'Normal', 'High', 'Urgent'] as const;

const RESPONSE_STATUS_OPTIONS = [
  { value: '', label: 'Blank' },
  { value: 'not_applicable', label: 'Not applicable' },
  { value: 'prefer_not_to_answer', label: 'Prefer not to answer' },
  { value: 'none', label: 'None (no issue)' },
] as const;

interface MemberCardState extends FamilyMemberInput {
  full_name: string;
  serial_number: number;
  booth_id: string;
  booth_code: string;
  booth_short: string;
  short_address: string;
  submitted_conflict: boolean;
}

function makeIdempotencyKey(visitId: string): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `fam-${visitId}-${crypto.randomUUID()}`;
  }
  return `fam-${visitId}-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function FamilySurveyPage() {
  const { user, loading: authLoading, refreshSession } = useAuth();
  const searchParams = useSearchParams();
  const initialVisitId = searchParams?.get('visitId') || null;
  const initialElectorId = searchParams?.get('electorId') || null;

  // Step 1: Primary voter search & consent gate (defaults to false — explicit consent required)
  const [primaryQuery, setPrimaryQuery] = useState('');
  const [primaryResults, setPrimaryResults] = useState<ElectorSearchItem[]>([]);
  const [searchingPrimary, setSearchingPrimary] = useState(false);
  const [primarySearchError, setPrimarySearchError] = useState<string | null>(null);
  const [assignedBoothCount, setAssignedBoothCount] = useState<number | null>(null);
  const [activePhases, setActivePhases] = useState<SurveyPhaseDetail[]>([]);
  const [selectedPhaseId, setSelectedPhaseId] = useState<string | null>(null);
  const [loadingPhases, setLoadingPhases] = useState(false);
  const [phasesError, setPhasesError] = useState<string | null>(null);
  const [effectiveBoothCodes, setEffectiveBoothCodes] = useState<string[]>([]);
  const [effectiveScopeLoaded, setEffectiveScopeLoaded] = useState(false);
  const [selectedPrimary, setSelectedPrimary] = useState<ElectorSearchItem | null>(null);
  const [consentGranted, setConsentGranted] = useState(false);
  const [starting, setStarting] = useState(false);
  const [declining, setDeclining] = useState(false);

  // Staged candidates selected from Family Mapping (always consent_granted: false until individually consented)
  const [stagedCandidates, setStagedCandidates] = useState<
    Array<HouseholdSuggestion & { relationship: string; relationship_confirmed: boolean }>
  >([]);

  // Optional respondent name (separate consent)
  const [respondentName, setRespondentName] = useState('');
  const [respondentNameConsent, setRespondentNameConsent] = useState(false);

  // Optional issue-photo evidence
  const [photos, setPhotos] = useState<VisitEvidencePhoto[]>([]);
  const [photoPurposeAck, setPhotoPurposeAck] = useState(false);
  const [uploadingPhoto, setUploadingPhoto] = useState(false);

  // Recent family drafts
  const [recentDrafts, setRecentDrafts] = useState<FamilySurveySummary[]>([]);
  const [loadingDrafts, setLoadingDrafts] = useState(false);

  // Active family interview state
  const [visit, setVisit] = useState<FamilySurveyDetail | null>(null);
  const [members, setMembers] = useState<MemberCardState[]>([]);
  const [sharedIssues, setSharedIssues] = useState<SharedBoothIssues>({
    categories: [],
    notes: '',
  });
  const [surveyQuestions, setSurveyQuestions] = useState<Question[]>([]);
  const [surveyAnswers, setSurveyAnswers] = useState<Record<string, string>>({});
  const [questionnaireLoadError, setQuestionnaireLoadError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<FamilyFeedback>({
    comments: '',
    suggestions: '',
    follow_up_consent: false,
    contact_phone: '',
  });

  // Add-family-member inline search
  const [showAddSearch, setShowAddSearch] = useState(false);
  const [memberQuery, setMemberQuery] = useState('');
  const [memberResults, setMemberResults] = useState<ElectorSearchItem[]>([]);
  const [searchingMember, setSearchingMember] = useState(false);

  // Save / Submit / Sync state
  const [saving, setSaving] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [syncBadge, setSyncBadge] = useState<'idle' | 'synced' | 'pending_sync' | 'failed'>(
    'idle'
  );
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const primaryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const memberTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const hydrateFromDetail = useCallback(async (detail: FamilySurveyDetail) => {
    setVisit(detail);
    const baseMembers: MemberCardState[] = detail.members.map((m) => ({
      elector_id: m.elector_id,
      is_primary: m.is_primary,
      consent_granted: m.consent_granted ?? m.is_primary,
      consented_at: m.consented_at ?? detail.consented_at,
      family_connection: m.family_connection ?? (m.is_primary ? 'Self' : 'Not specified'),
      colour_grade: m.colour_grade,
      personal_issue: m.personal_issue ?? '',
      personal_issue_category: m.personal_issue_category ?? '',
      follow_up_priority: m.follow_up_priority ?? '',
      remarks: m.remarks ?? '',
      response_status: m.response_status ?? '',
      full_name: m.full_name,
      serial_number: m.serial_number,
      booth_id: m.booth_id,
      booth_code: m.booth_code,
      booth_short: m.booth_short,
      short_address: m.short_address,
      submitted_conflict: m.submitted_conflict,
    }));
    setMembers(baseMembers);
    setSharedIssues({
      categories: detail.shared_booth_issues?.categories ?? [],
      notes: detail.shared_booth_issues?.notes ?? '',
    });
    setFeedback({
      comments: detail.family_feedback?.comments ?? '',
      suggestions: detail.family_feedback?.suggestions ?? '',
      follow_up_consent: Boolean(detail.family_feedback?.follow_up_consent),
      contact_phone: detail.family_feedback?.contact_phone ?? '',
    });
    setSurveyAnswers(
      Object.fromEntries(
        (detail.answers ?? [])
          .filter((answer) => answer.elector_id == null)
          .map((answer) => [answer.question_id, answer.text_value ?? ''])
      )
    );
    setQuestionnaireLoadError(null);
    try {
      const questionnaire = await apiRequest<{ questions: Question[] }>(
        `/questionnaires/${detail.survey_version_id}`
      );
      setSurveyQuestions(questionnaire.questions ?? []);
    } catch (loadError) {
      setSurveyQuestions([]);
      setQuestionnaireLoadError(
        loadError instanceof ApiError
          ? loadError.message
          : 'Unable to load this survey version. Save and submit are paused until questions load.'
      );
    }
    setRespondentName(detail.respondent_name ?? '');
    setRespondentNameConsent(Boolean(detail.respondent_name_consent_at));

    try {
      const evidenceList = await apiRequest<VisitEvidencePhoto[]>(
        `/visits/${detail.visit_id}/evidence`
      );
      setPhotos(evidenceList);
    } catch {
      setPhotos([]);
    }

    // Check if there is an unsynced local IndexedDB payload for this visit
    const pending = await getPendingFamilySubmission(detail.visit_id);
    if (pending && detail.status === 'draft') {
      setSyncBadge(pending.status === 'failed' ? 'failed' : 'pending_sync');
    } else if (detail.status === 'submitted') {
      setSyncBadge('synced');
    }
  }, []);

  const loadRecentDrafts = useCallback(async () => {
    setLoadingDrafts(true);
    try {
      const items = await apiRequest<FamilySurveySummary[]>(
        '/me/family-surveys?status=draft&limit=10'
      );
      setRecentDrafts(items);
    } catch {
      // non-fatal
    } finally {
      setLoadingDrafts(false);
    }
  }, []);

  const loadVisitById = useCallback(
    async (visitId: string) => {
      setError(null);
      try {
        const detail = await apiRequest<FamilySurveyDetail>(
          `/visits/${visitId}/family-members`
        );
        await hydrateFromDetail(detail);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : 'Unable to load family survey draft.'
        );
      }
    },
    [hydrateFromDetail]
  );

  const loadPhaseAndScope = useCallback(async () => {
    if (!user) return;
    setLoadingPhases(true);
    setPhasesError(null);
    try {
      const [phaseRows, boothRows] = await Promise.all([
        apiRequest<SurveyPhaseDetail[]>('/me/phases'),
        apiRequest<Array<{ booth_id: string; booth_code: string }>>('/me/booths'),
      ]);
      const filtered = filterActiveSurveyorPhases(phaseRows, user.id);
      setActivePhases(filtered);
      setSelectedPhaseId((prev) => resolveSelectedPhaseId(filtered, prev));
      const codes = Array.from(new Set(boothRows.map((b) => b.booth_code))).sort();
      setEffectiveBoothCodes(codes);
      setAssignedBoothCount(codes.length);
      setEffectiveScopeLoaded(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        await refreshSession();
        setPhasesError('Your session has expired. Please sign in again.');
      } else {
        setPhasesError(
          err instanceof ApiError
            ? `${err.message}${err.requestId ? ` (Ref: ${err.requestId})` : ''}`
            : 'Unable to load active fieldwork phase.'
        );
      }
    } finally {
      setLoadingPhases(false);
    }
  }, [user, refreshSession]);

  useEffect(() => {
    if (authLoading || !user) return;
    void loadPhaseAndScope();
    if (initialVisitId) {
      void loadVisitById(initialVisitId);
    } else {
      void loadRecentDrafts();
      if (initialElectorId) {
        void (async () => {
          try {
            const elector = await apiRequest<ElectorSearchItem>(
              `/me/electors/${encodeURIComponent(initialElectorId)}`
            );
            setSelectedPrimary(elector);
            setPrimaryQuery(elector.full_name);
          } catch (err) {
            if (err instanceof ApiError && err.status === 401) {
              await refreshSession();
            }
            setError(
              err instanceof ApiError
                ? `${err.message}${err.requestId ? ` (Ref: ${err.requestId})` : ''}`
                : 'Unable to load the selected voter record.'
            );
          }
        })();
      }
    }
  }, [
    authLoading,
    user,
    initialVisitId,
    initialElectorId,
    loadPhaseAndScope,
    loadVisitById,
    loadRecentDrafts,
    refreshSession,
  ]);

  // Debounced server-side primary voter search
  useEffect(() => {
    if (primaryTimerRef.current) clearTimeout(primaryTimerRef.current);
    const trimmed = primaryQuery.trim();
    if (!trimmed) {
      setPrimaryResults([]);
      setSearchingPrimary(false);
      return;
    }
    setSearchingPrimary(true);
    setPrimarySearchError(null);
    primaryTimerRef.current = setTimeout(async () => {
      try {
        const items = await apiRequest<ElectorSearchItem[]>(
          `/me/electors/search?q=${encodeURIComponent(trimmed)}&limit=20`
        );
        setPrimaryResults(items);
        if (items.length === 0 && assignedBoothCount === null) {
          try {
            const booths = await apiRequest<Array<{ booth_id: string }>>('/me/booths');
            setAssignedBoothCount(booths.length);
          } catch {
            // ignore
          }
        }
      } catch (err) {
        setPrimaryResults([]);
        if (err instanceof ApiError && err.status === 401) {
          await refreshSession();
          setPrimarySearchError('Your session has expired. Please sign in again.');
        } else {
          setPrimarySearchError(
            err instanceof ApiError
              ? `${err.message}${err.requestId ? ` (Ref: ${err.requestId})` : ''}`
              : 'Unable to search voters. Check connection.'
          );
        }
      } finally {
        setSearchingPrimary(false);
      }
    }, 300);
    return () => {
      if (primaryTimerRef.current) clearTimeout(primaryTimerRef.current);
    };
  }, [primaryQuery]);

  // Debounced server-side family member search
  useEffect(() => {
    if (memberTimerRef.current) clearTimeout(memberTimerRef.current);
    const trimmed = memberQuery.trim();
    if (!trimmed || !showAddSearch) {
      setMemberResults([]);
      setSearchingMember(false);
      return;
    }
    setSearchingMember(true);
    memberTimerRef.current = setTimeout(async () => {
      try {
        const items = await apiRequest<ElectorSearchItem[]>(
          `/me/electors/search?q=${encodeURIComponent(trimmed)}&limit=20`
        );
        setMemberResults(items);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Family member search failed.');
      } finally {
        setSearchingMember(false);
      }
    }, 300);
    return () => {
      if (memberTimerRef.current) clearTimeout(memberTimerRef.current);
    };
  }, [memberQuery, showAddSearch]);

  useEffect(() => {
    if (!selectedPrimary || visit || authLoading || !user) return;
    setStagedCandidates([]);
  }, [selectedPrimary, visit, authLoading, user]);

  const handleStageMappedCandidate = (cand: FamilyMapCandidate, relationship: string) => {
    const asSuggestion: HouseholdSuggestion = {
      elector_id: cand.elector_id,
      full_name: cand.full_name,
      relative_name: cand.relative_name,
      serial_number: cand.serial_number,
      booth_id: cand.booth_id,
      booth_code: cand.booth_code,
      booth_short: cand.booth_short,
      house_no: cand.house_no,
      section_name: cand.section_name,
      short_address: cand.short_address,
      match_type:
        cand.evidence_category === 'STRONG_SOURCE_MATCH'
          ? 'STRONG_ROLL_RELATIONSHIP_MATCH'
          : 'POSSIBLE_SAME_HOUSEHOLD',
      match_reasons: cand.match_reasons,
      already_submitted: cand.already_submitted,
      is_different_booth: cand.is_different_booth,
    };
    handleStageCandidate(asSuggestion, relationship);
  };

  const handleStageCandidate = (cand: HouseholdSuggestion, relationship: string) => {
    setStagedCandidates((prev) => {
      if (prev.some((c) => c.elector_id === cand.elector_id)) return prev;
      return [
        ...prev,
        {
          ...cand,
          relationship: relationship || 'Not specified',
          relationship_confirmed: relationship !== '' && relationship !== 'Not specified',
        },
      ];
    });
  };

  const handleStartFamilyInterview = async () => {
    if (!selectedPrimary || !consentGranted) return;
    setStarting(true);
    setError(null);
    setNotice(null);
    try {
      const detail = await apiRequest<FamilySurveyDetail>('/me/family-interviews', {
        method: 'POST',
        body: JSON.stringify({
          primary_elector_id: selectedPrimary.elector_id,
          consent_granted: true,
        }),
      });
      await hydrateFromDetail(detail);
      if (stagedCandidates.length > 0) {
        setMembers((prev) => {
          const existingIds = new Set(prev.map((m) => m.elector_id));
          const additions: MemberCardState[] = stagedCandidates
            .filter((c) => !existingIds.has(c.elector_id))
            .map((c) => ({
              elector_id: c.elector_id,
              is_primary: false,
              consent_granted: false,
              consented_at: null,
              family_connection: c.relationship || 'Not specified',
              colour_grade: 'not_recorded',
              personal_issue: '',
              personal_issue_category: '',
              full_name: c.full_name,
              serial_number: c.serial_number,
              booth_id: c.booth_id,
              booth_code: c.booth_code,
              booth_short: c.booth_short,
              short_address: c.short_address,
              submitted_conflict: c.already_submitted,
            }));
          return [...prev, ...additions];
        });
        setStagedCandidates([]);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        await refreshSession();
        setError('Your session has expired. Please sign in again.');
      } else {
        setError(
          err instanceof ApiError
            ? `${err.message}${err.requestId ? ` (Ref: ${err.requestId})` : ''}`
            : 'Could not start family interview.'
        );
      }
    } finally {
      setStarting(false);
    }
  };

  const handleDeclineConsent = async () => {
    if (!selectedPrimary) return;
    setDeclining(true);
    setError(null);
    setNotice(null);
    try {
      await apiRequest('/me/family-interviews', {
        method: 'POST',
        body: JSON.stringify({
          primary_elector_id: selectedPrimary.elector_id,
          consent_granted: false,
        }),
      });
      setNotice('Consent declined recorded. No voter-linked survey record was created.');
    } catch (err) {
      if (err instanceof ApiError && err.code === 'CONSENT_DECLINED') {
        setSelectedPrimary(null);
        setPrimaryQuery('');
        setPrimaryResults([]);
        setConsentGranted(false);
        setNotice('Consent declined recorded. No voter-linked survey record was created.');
      } else {
        setError(err instanceof ApiError ? err.message : 'Could not record consent decline.');
      }
    } finally {
      setDeclining(false);
    }
  };

  const handlePhotoUpload = async (file: File | null) => {
    if (!visit || !file || !photoPurposeAck) return;
    setUploadingPhoto(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('purpose_acknowledged', 'true');
      const csrfMatch = document.cookie.match(/(?:^|; )mapu_csrf=([^;]*)/);
      const headers: Record<string, string> = {};
      if (csrfMatch) headers['X-CSRF-Token'] = decodeURIComponent(csrfMatch[1]);
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL || '/api/v1'}/visits/${visit.visit_id}/evidence`,
        {
          method: 'POST',
          credentials: 'include',
          headers,
          body: formData,
        }
      );
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new ApiError(res.status, body.code || 'UPLOAD_FAILED', body.message || 'Photo upload failed.');
      }
      const uploaded: VisitEvidencePhoto = await res.json();
      setPhotos((prev) => [...prev, uploaded]);
      setNotice('Infrastructure photo attached.');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Photo upload failed.');
    } finally {
      setUploadingPhoto(false);
    }
  };

  const handleAddFamilyMember = (item: ElectorSearchItem) => {
    setError(null);
    if (members.some((m) => m.elector_id === item.elector_id)) {
      setError(`${item.full_name} is already added to this family survey.`);
      return;
    }
    setMembers((prev) => [
      ...prev,
      {
        elector_id: item.elector_id,
        is_primary: false,
        consent_granted: false,
        consented_at: null,
        family_connection: 'Not specified',
        colour_grade: 'not_recorded',
        personal_issue: '',
        personal_issue_category: '',
        full_name: item.full_name,
        serial_number: item.serial_number,
        booth_id: item.booth_id,
        booth_code: item.booth_code,
        booth_short: item.booth_short,
        short_address: item.short_address,
        submitted_conflict: item.submitted_conflict,
      },
    ]);
    setMemberQuery('');
    setMemberResults([]);
    setShowAddSearch(false);
  };

  const handleRemoveMember = (electorId: string) => {
    setMembers((prev) => prev.filter((m) => m.elector_id !== electorId || m.is_primary));
  };

  const updateMember = (electorId: string, patch: Partial<MemberCardState>) => {
    setMembers((prev) =>
      prev.map((m) => (m.elector_id === electorId ? { ...m, ...patch } : m))
    );
  };

  const toggleSharedCategory = (category: string) => {
    setSharedIssues((prev) => {
      const exists = prev.categories.includes(category);
      return {
        ...prev,
        categories: exists
          ? prev.categories.filter((c) => c !== category)
          : [...prev.categories, category],
      };
    });
  };

  const persistFamilySurvey = async (submit: boolean) => {
    if (!visit) return;
    if (submit) setSubmitting(true);
    else setSaving(true);
    setError(null);
    setNotice(null);

    if (questionnaireLoadError) {
      setError('The questionnaire could not be loaded. Reopen this survey or retry before submitting.');
      setSaving(false);
      setSubmitting(false);
      return;
    }

    const idempotencyKey = makeIdempotencyKey(visit.visit_id);
    const payloadMembers: FamilyMemberInput[] = members
      .filter((m) => m.is_primary || m.consent_granted)
      .map((m) => ({
        elector_id: m.elector_id,
        is_primary: m.is_primary,
        consent_granted: m.is_primary ? true : m.consent_granted,
        consented_at: m.consented_at ?? null,
        family_connection: m.family_connection || null,
        colour_grade: m.colour_grade,
        personal_issue: m.personal_issue?.trim() || null,
        personal_issue_category: m.personal_issue_category?.trim() || null,
        follow_up_priority: m.follow_up_priority?.trim() || null,
        remarks: m.remarks?.trim() || null,
        response_status: m.response_status?.trim() || null,
      }));

    const cleanedIssues: SharedBoothIssues = {
      categories: sharedIssues.categories,
      notes: sharedIssues.notes?.trim() || null,
    };

    const familyAnswers: FamilyAnswerInput[] = surveyQuestions
      .filter((question) =>
        ['first_priority_issue', 'major_community_issues'].includes(question.question_key)
      )
      .filter((question): question is Question & { id: string } => Boolean(question.id))
      .map((question) => ({
        question_id: question.id,
        elector_id: null,
        option_ids: [],
        yes_no_value: null,
        numeric_value: null,
        text_value: surveyAnswers[question.id]?.trim() || null,
      }));

    const cleanedFeedback: FamilyFeedback = {
      comments: feedback.comments?.trim() || null,
      suggestions: feedback.suggestions?.trim() || null,
      follow_up_consent: Boolean(feedback.follow_up_consent),
      contact_phone: feedback.contact_phone?.trim() || null,
    };

    // Save locally first so no field data is lost if network drops
    await savePendingFamilySubmission({
      visitId: visit.visit_id,
      versionLock: visit.version_lock,
      idempotencyKey,
      members: payloadMembers,
      sharedBoothIssues: cleanedIssues,
      familyFeedback: cleanedFeedback,
      answers: familyAnswers,
      submit,
      status: 'pending_sync',
      updatedAt: new Date().toISOString(),
    });

    try {
      const updated = await apiRequest<FamilySurveyDetail>(
        `/visits/${visit.visit_id}/family-members`,
        {
          method: 'PUT',
          headers: submit ? { 'Idempotency-Key': idempotencyKey } : undefined,
          body: JSON.stringify({
            version_lock: visit.version_lock,
            members: payloadMembers,
            shared_booth_issues: cleanedIssues,
            family_feedback: cleanedFeedback,
            answers: familyAnswers,
            respondent_name: respondentNameConsent ? respondentName.trim() || null : null,
            respondent_name_consent: respondentNameConsent,
            submit,
          }),
        }
      );
      await removePendingFamilySubmission(visit.visit_id);
      await hydrateFromDetail(updated);
      setSyncBadge('synced');
      setNotice(
        submit
          ? `Family survey submitted (${updated.members.length} voter${updated.members.length === 1 ? '' : 's'}).`
          : 'Family draft saved.'
      );
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.message : 'Network error — saved locally for retry.';
      await savePendingFamilySubmission({
        visitId: visit.visit_id,
        versionLock: visit.version_lock,
        idempotencyKey,
        members: payloadMembers,
        sharedBoothIssues: cleanedIssues,
        familyFeedback: cleanedFeedback,
        answers: familyAnswers,
        submit,
        status: 'failed',
        lastError: msg,
        updatedAt: new Date().toISOString(),
      });
      setSyncBadge('failed');
      setError(msg);
    } finally {
      setSaving(false);
      setSubmitting(false);
    }
  };

  const resetForNextFamily = () => {
    setVisit(null);
    setMembers([]);
    setSelectedPrimary(null);
    setPrimaryQuery('');
    setPrimaryResults([]);
    setSharedIssues({ categories: [], notes: '' });
    setSurveyQuestions([]);
    setSurveyAnswers({});
    setQuestionnaireLoadError(null);
    setFeedback({
      comments: '',
      suggestions: '',
      follow_up_consent: false,
      contact_phone: '',
    });
    setSyncBadge('idle');
    setError(null);
    setNotice(null);
    void loadRecentDrafts();
  };

  return (
    <SurveyorMobileShell title="MapU Family Survey" subtitle="Booth-auto family collection">
      <div className="space-y-4 pb-24">
        <div className="flex items-center justify-between gap-2">
          <Link
            href="/field"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-mapu-navy"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Home</span>
          </Link>
          {syncBadge !== 'idle' && (
            <div className="flex items-center gap-1.5">
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  syncBadge === 'synced'
                    ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                    : syncBadge === 'pending_sync'
                      ? 'bg-amber-50 text-amber-800 border border-amber-200'
                      : 'bg-rose-50 text-rose-700 border border-rose-200'
                }`}
              >
                {syncBadge === 'synced' ? (
                  <CheckCircle2 className="w-3.5 h-3.5" />
                ) : (
                  <CloudOff className="w-3.5 h-3.5" />
                )}
                {syncBadge === 'synced'
                  ? 'Synced'
                  : syncBadge === 'pending_sync'
                    ? 'Pending Sync'
                    : 'Sync Failed — Retry'}
              </span>
              {(syncBadge === 'failed' || syncBadge === 'pending_sync') &&
                visit?.status === 'draft' && (
                  <button
                    type="button"
                    disabled={saving || submitting}
                    onClick={() => void persistFamilySurvey(false)}
                    className="text-[11px] font-bold text-mapu-navy underline"
                  >
                    Retry Sync
                  </button>
                )}
            </div>
          )}
        </div>

        {!authLoading && !user && (
          <div
            role="alert"
            className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900 space-y-2"
          >
            <div className="font-bold">Session expired or not signed in</div>
            <p>Please sign in again to search voters and record family interviews.</p>
            <Link
              href="/login"
              className="inline-flex items-center rounded-lg bg-mapu-navy px-3 py-2 text-xs font-bold text-white"
            >
              Sign in
            </Link>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-rose-300 bg-rose-50 p-3 text-xs text-rose-800 flex items-start gap-2"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1">{error}</div>
          </div>
        )}

        {notice && (
          <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs text-emerald-800 flex items-start gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            <div className="flex-1">{notice}</div>
          </div>
        )}

        {/* PHASE 1: Active Fieldwork Phase + Primary Voter Search (no booth dropdown) */}
        {!visit && (
          <div className="space-y-4">
            {user && (
              <ActivePhasePanel
                phases={activePhases}
                selectedPhaseId={selectedPhaseId}
                onSelectPhase={setSelectedPhaseId}
                surveyorName={user.display_name}
                effectiveBoothCodes={effectiveBoothCodes}
                effectiveScopeLoaded={effectiveScopeLoaded}
                loading={loadingPhases}
                error={phasesError}
                onRefresh={() => void loadPhaseAndScope()}
              />
            )}

            <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-3">
              <div>
                <h2 className="text-sm font-bold text-mapu-navy">
                  1. Search Primary Voter
                </h2>
                <p className="text-xs text-mapu-muted mt-0.5">
                  Search by voter name or electoral serial number. Booth is detected automatically.
                </p>
              </div>

              <div className="relative">
                <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={primaryQuery}
                  onChange={(e) => {
                    setPrimaryQuery(e.target.value);
                    setSelectedPrimary(null);
                  }}
                  placeholder="Search Voter Name / Electoral Serial Number"
                  className="w-full rounded-xl border border-mapu-border bg-mapu-canvas pl-9 pr-3 py-3 text-sm text-mapu-navy focus:border-mapu-navy focus:bg-white focus:outline-none"
                />
              </div>

              {searchingPrimary && (
                <div className="flex items-center gap-2 text-xs text-mapu-muted py-1">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Searching authorised voter records…</span>
                </div>
              )}

              {primarySearchError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                >
                  {primarySearchError}
                </div>
              )}

              {!searchingPrimary &&
                !primarySearchError &&
                primaryQuery.trim() &&
                primaryResults.length === 0 && (
                  <div className="text-xs text-mapu-muted py-2">
                    {formatEmptySearchMessage(effectiveBoothCodes, effectiveScopeLoaded)}
                  </div>
                )}

              {primaryResults.length > 0 && !selectedPrimary && (
                <div className="divide-y divide-mapu-border rounded-xl border border-mapu-border overflow-hidden max-h-80 overflow-y-auto">
                  {primaryResults.map((item) => (
                    <button
                      key={item.elector_id}
                      type="button"
                      disabled={item.submitted_conflict}
                      onClick={() => setSelectedPrimary(item)}
                      className="w-full text-left p-3 hover:bg-mapu-canvas active:bg-mapu-canvas disabled:opacity-50 flex items-start justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-mapu-navy truncate">
                          {item.full_name}
                        </div>
                        <div className="text-xs text-mapu-muted mt-0.5">
                          Serial #{item.serial_number} · {item.booth_code}
                          {item.relative_name ? ` · ${item.relative_name}` : ''}
                        </div>
                      </div>
                      {item.submitted_conflict ? (
                        <span className="shrink-0 rounded-md bg-rose-50 px-2 py-0.5 text-[10px] font-semibold text-rose-700 border border-rose-200">
                          Already Surveyed
                        </span>
                      ) : (
                        <span className="shrink-0 rounded-md bg-mapu-navy/10 px-2 py-0.5 text-[10px] font-semibold text-mapu-navy">
                          Select
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              )}

              {selectedPrimary && (
                <div className="rounded-xl border border-mapu-navy/25 bg-mapu-canvas p-3.5 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-bold text-mapu-navy">
                        {selectedPrimary.full_name}
                      </div>
                      <div className="text-xs text-mapu-muted mt-0.5">
                        Serial #{selectedPrimary.serial_number} · {selectedPrimary.short_address}
                      </div>
                    </div>
                    <span className="shrink-0 rounded-md bg-mapu-navy text-white px-2 py-0.5 text-[11px] font-bold">
                      {selectedPrimary.booth_code}
                    </span>
                  </div>

                  <label className="flex items-start gap-2.5 text-xs text-mapu-navy cursor-pointer pt-1">
                    <input
                      type="checkbox"
                      checked={consentGranted}
                      onChange={(e) => setConsentGranted(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-mapu-border accent-mapu-navy"
                    />
                    <span>
                      The primary respondent has explicitly consented to participate in this
                      community research survey.
                    </span>
                  </label>
                  <p className="text-[11px] text-mapu-slate leading-relaxed">
                    Every additional family member must independently consent before their personal
                    details or survey answers are saved.
                  </p>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={handleStartFamilyInterview}
                      disabled={starting || declining || !consentGranted}
                      className="survey-touch-target w-full rounded-xl bg-mapu-navy px-4 py-3 text-sm font-bold text-white flex items-center justify-center gap-2 disabled:opacity-50"
                    >
                      {starting ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Users className="w-4 h-4" />
                      )}
                      <span>{starting ? 'Starting…' : 'Start Family Survey'}</span>
                    </button>
                    <button
                      type="button"
                      onClick={handleDeclineConsent}
                      disabled={starting || declining}
                      className="survey-touch-target w-full rounded-xl border border-rose-300 bg-white px-4 py-3 text-sm font-semibold text-rose-700 flex items-center justify-center gap-2 disabled:opacity-50"
                    >
                      {declining ? 'Recording…' : 'Consent Declined'}
                    </button>
                  </div>

                  {/* Advanced Family Relationship Mapping Engine */}
                  <FamilyMappingPanel
                    primaryElectorId={selectedPrimary.elector_id}
                    stagedIds={stagedCandidates.map((c) => c.elector_id)}
                    onStageCandidate={handleStageMappedCandidate}
                  />
                </div>
              )}
            </section>

            {/* Recent Family Drafts */}
            {!loadingDrafts && recentDrafts.length > 0 && (
              <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wide text-mapu-muted">
                    Saved Family Drafts ({recentDrafts.length})
                  </h3>
                  <button
                    type="button"
                    onClick={loadRecentDrafts}
                    className="text-xs font-semibold text-mapu-navy inline-flex items-center gap-1"
                  >
                    <RefreshCw className="w-3 h-3" /> Refresh
                  </button>
                </div>
                <div className="space-y-2">
                  {recentDrafts.map((d) => (
                    <button
                      key={d.visit_id}
                      type="button"
                      onClick={() => void loadVisitById(d.visit_id)}
                      className="w-full text-left rounded-xl border border-mapu-border p-3 hover:bg-mapu-canvas flex items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-mapu-navy truncate">
                          {d.primary_voter_name || d.reference_code || 'Family Draft'}
                        </div>
                        <div className="text-xs text-mapu-muted">
                          {d.booth_code} · {d.member_count} member
                          {d.member_count === 1 ? '' : 's'}
                        </div>
                      </div>
                      <span className="shrink-0 text-xs font-bold text-mapu-navy">Resume →</span>
                    </button>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}

        {/* PHASE 2: Active Family Survey Form */}
        {visit && (
          <div className="space-y-4">
            {/* Auto-detected Booth Header */}
            <section className="rounded-xl border border-mapu-border bg-white p-3.5 shadow-xs flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-xs font-bold uppercase tracking-wide text-mapu-muted">
                  Auto-Detected Booth
                </div>
                <div className="text-sm font-bold text-mapu-navy truncate">
                  {visit.booth_short}
                </div>
              </div>
              <span
                className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                  visit.status === 'submitted'
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                {visit.status}
              </span>
            </section>

            {/* Submitted Receipt Banner */}
            {visit.status === 'submitted' && (
              <section className="rounded-xl border border-emerald-300 bg-emerald-50 p-4 space-y-3">
                <div className="flex items-center gap-2 text-emerald-800 font-bold text-sm">
                  <CheckCircle2 className="w-5 h-5" />
                  <span>Family Survey Submitted</span>
                </div>
                <p className="text-xs text-emerald-900">
                  Reference: <span className="font-mono font-semibold">{visit.reference_code}</span> ·{' '}
                  {members.length} family member{members.length === 1 ? '' : 's'} recorded.
                </p>
                <button
                  type="button"
                  onClick={resetForNextFamily}
                  className="survey-touch-target w-full rounded-xl bg-mapu-navy px-4 py-3 text-sm font-bold text-white"
                >
                  Start Next Family Interview
                </button>
              </section>
            )}

            {/* Family Members Section */}
            <section className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-mapu-navy">
                  Family Members ({members.length})
                </h2>
                {visit.status === 'draft' && (
                  <button
                    type="button"
                    onClick={() => setShowAddSearch((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-mapu-navy px-3 py-2 text-xs font-bold text-white"
                  >
                    <UserPlus className="w-3.5 h-3.5" />
                    <span>Add Family Members (+)</span>
                  </button>
                )}
              </div>

              {/* Inline Add Family Member Search */}
              {showAddSearch && visit.status === 'draft' && (
                <div className="rounded-xl border border-mapu-navy/30 bg-white p-3.5 shadow-xs space-y-2.5">
                  <div className="relative">
                    <Search className="w-4 h-4 text-mapu-muted absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="search"
                      value={memberQuery}
                      onChange={(e) => setMemberQuery(e.target.value)}
                      placeholder="Search family member name or serial #"
                      autoFocus
                      className="w-full rounded-xl border border-mapu-border bg-mapu-canvas pl-9 pr-3 py-2.5 text-sm text-mapu-navy focus:border-mapu-navy focus:bg-white focus:outline-none"
                    />
                  </div>
                  {searchingMember && (
                    <div className="text-xs text-mapu-muted flex items-center gap-1.5">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" /> Searching…
                    </div>
                  )}
                  {memberResults.length > 0 && (
                    <div className="divide-y divide-mapu-border rounded-xl border border-mapu-border max-h-60 overflow-y-auto">
                      {memberResults.map((item) => {
                        const alreadyAdded = members.some(
                          (m) => m.elector_id === item.elector_id
                        );
                        return (
                          <button
                            key={item.elector_id}
                            type="button"
                            disabled={alreadyAdded || item.submitted_conflict}
                            onClick={() => handleAddFamilyMember(item)}
                            className="w-full text-left p-2.5 hover:bg-mapu-canvas disabled:opacity-50 flex items-center justify-between gap-2"
                          >
                            <div className="min-w-0">
                              <div className="text-sm font-semibold text-mapu-navy truncate">
                                {item.full_name}
                              </div>
                              <div className="text-xs text-mapu-muted">
                                Serial #{item.serial_number} · {item.booth_code}
                                {item.booth_id !== visit.booth_id ? ' (Different Booth)' : ''}
                              </div>
                            </div>
                            <span className="shrink-0 text-xs font-bold text-mapu-navy">
                              {alreadyAdded
                                ? 'Added'
                                : item.submitted_conflict
                                  ? 'Surveyed'
                                  : '+ Add'}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}

              {/* Individual Member Cards */}
              {members.map((m, idx) => (
                <div
                  key={m.elector_id}
                  className="rounded-xl border border-mapu-border bg-white p-3.5 shadow-xs space-y-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span className="text-sm font-bold text-mapu-navy">
                          {idx + 1}. {m.full_name}
                        </span>
                        {m.is_primary && (
                          <span className="rounded bg-mapu-navy/10 px-1.5 py-0.5 text-[10px] font-bold text-mapu-navy">
                            Primary
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-mapu-muted mt-0.5">
                        Serial #{m.serial_number} · {m.booth_code}
                      </div>
                    </div>
                    {!m.is_primary && visit.status === 'draft' && (
                      <button
                        type="button"
                        onClick={() => handleRemoveMember(m.elector_id)}
                        className="p-1.5 text-rose-600 hover:bg-rose-50 rounded-lg"
                        aria-label={`Remove ${m.full_name}`}
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>

                  {m.submitted_conflict && (
                    <div className="rounded-lg bg-amber-50 border border-amber-200 px-2.5 py-1.5 text-[11px] text-amber-800 flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      <span>This voter is already in another submitted survey.</span>
                    </div>
                  )}

                  {!m.is_primary && (
                    <div className="rounded-lg border border-mapu-border bg-mapu-canvas p-2.5 space-y-1">
                      <label className="flex items-start gap-2 text-xs text-mapu-navy cursor-pointer">
                        <input
                          type="checkbox"
                          disabled={visit.status === 'submitted'}
                          checked={m.consent_granted}
                          onChange={(e) =>
                            updateMember(m.elector_id, {
                              consent_granted: e.target.checked,
                              consented_at: e.target.checked ? new Date().toISOString() : null,
                            })
                          }
                          className="mt-0.5 h-4 w-4 rounded border-mapu-border accent-mapu-navy"
                        />
                        <span>
                          Participant independently gave consent to participate and record their
                          details.
                        </span>
                      </label>
                      {!m.consent_granted && (
                        <p className="text-[11px] text-amber-800">
                          Consent not granted — this person will be excluded from submission and no
                          voter-linked record will be saved.
                        </p>
                      )}
                    </div>
                  )}

                  {/* Family Connection */}
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1">
                      Family Connection
                    </label>
                    <select
                      disabled={visit.status === 'submitted'}
                      value={m.family_connection || 'Not specified'}
                      onChange={(e) =>
                        updateMember(m.elector_id, { family_connection: e.target.value })
                      }
                      className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy"
                    >
                      {FAMILY_CONNECTIONS.map((conn) => (
                        <option key={conn} value={conn}>
                          {conn}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Independent Colour Grade */}
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted mb-1.5">
                      Colour Grade (Independent)
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      {COLOUR_OPTIONS.map((opt) => {
                        const active = m.colour_grade === opt.value;
                        return (
                          <button
                            key={opt.value}
                            type="button"
                            disabled={visit.status === 'submitted'}
                            onClick={() =>
                              updateMember(m.elector_id, { colour_grade: opt.value })
                            }
                            className={`survey-touch-target rounded-lg border px-2.5 py-2 text-xs font-bold transition-colors ${
                              active
                                ? opt.activeClass
                                : 'border-mapu-border bg-white text-mapu-navy hover:bg-mapu-canvas'
                            }`}
                          >
                            {opt.label}
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  {/* Independent Personal Issue */}
                  <div className="space-y-1.5">
                    <label className="block text-[11px] font-semibold uppercase tracking-wide text-mapu-muted">
                      Personal Issue (Optional)
                    </label>
                    <select
                      disabled={visit.status === 'submitted'}
                      value={m.personal_issue_category || ''}
                      onChange={(e) =>
                        updateMember(m.elector_id, {
                          personal_issue_category: e.target.value,
                        })
                      }
                      className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-xs text-mapu-navy"
                    >
                      <option value="">Select category (optional)</option>
                      {PERSONAL_ISSUE_CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </select>
                    <textarea
                      rows={2}
                      disabled={visit.status === 'submitted'}
                      value={m.personal_issue || ''}
                      onChange={(e) =>
                        updateMember(m.elector_id, { personal_issue: e.target.value })
                      }
                      placeholder="Personal issue for this voter (if any)"
                      className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
                    />
                    <div className="grid grid-cols-2 gap-2">
                      <select
                        disabled={visit.status === 'submitted'}
                        value={m.response_status || ''}
                        onChange={(e) =>
                          updateMember(m.elector_id, { response_status: e.target.value })
                        }
                        className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-2 text-xs text-mapu-navy"
                        aria-label="Response status"
                      >
                        {RESPONSE_STATUS_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            Status: {opt.label}
                          </option>
                        ))}
                      </select>
                      <select
                        disabled={visit.status === 'submitted'}
                        value={m.follow_up_priority || 'Not specified'}
                        onChange={(e) =>
                          updateMember(m.elector_id, { follow_up_priority: e.target.value })
                        }
                        className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-2.5 py-2 text-xs text-mapu-navy"
                        aria-label="Follow-up priority"
                      >
                        {FOLLOW_UP_PRIORITIES.map((p) => (
                          <option key={p} value={p}>
                            Priority: {p}
                          </option>
                        ))}
                      </select>
                    </div>
                    <input
                      type="text"
                      disabled={visit.status === 'submitted'}
                      value={m.remarks || ''}
                      onChange={(e) =>
                        updateMember(m.elector_id, { remarks: e.target.value })
                      }
                      placeholder="Optional additional remarks"
                      className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-xs text-mapu-navy focus:bg-white focus:outline-none"
                    />
                  </div>
                </div>
              ))}
            </section>

            {/* First-priority and community-issue questionnaire answers */}
            <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-3">
              <div>
                <h3 className="text-sm font-bold text-mapu-navy">Survey Answers</h3>
                <p className="text-xs text-mapu-muted">
                  Record the respondent’s answers to the published questionnaire. Blank answers remain unrecorded.
                </p>
              </div>
              {questionnaireLoadError && (
                <p role="alert" className="text-xs text-rose-700">{questionnaireLoadError}</p>
              )}
              {surveyQuestions
                .filter((question) =>
                  ['first_priority_issue', 'major_community_issues'].includes(question.question_key)
                )
                .sort((a, b) => a.display_order - b.display_order)
                .map((question) => (
                  <label key={question.id} className="block space-y-1.5">
                    <span className="text-xs font-semibold text-mapu-navy">{question.prompt_text}</span>
                    <textarea
                      rows={2}
                      disabled={visit.status === 'submitted' || saving || submitting || Boolean(questionnaireLoadError)}
                      value={surveyAnswers[question.id ?? ''] ?? ''}
                      onChange={(event) =>
                        setSurveyAnswers((previous) => ({
                          ...previous,
                          [question.id ?? '']: event.target.value,
                        }))
                      }
                      placeholder="Enter the response recorded from the respondent"
                      className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
                    />
                  </label>
                ))}
              {!questionnaireLoadError &&
                surveyQuestions.length > 0 &&
                !surveyQuestions.some((question) =>
                  ['first_priority_issue', 'major_community_issues'].includes(question.question_key)
                ) && (
                  <p className="text-xs text-amber-800">
                    This questionnaire version does not contain the expected issue and first-priority fields.
                  </p>
                )}
            </section>

            {/* Shared Booth Issues */}
            <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-3">
              <div>
                <h3 className="text-sm font-bold text-mapu-navy">
                  Shared Booth Issues (Asked Once)
                </h3>
                <p className="text-xs text-mapu-muted">
                  Select common locality/booth issues shared by this family.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {SHARED_BOOTH_ISSUE_OPTIONS.map((issue) => {
                  const selected = sharedIssues.categories.includes(issue);
                  return (
                    <button
                      key={issue}
                      type="button"
                      disabled={visit.status === 'submitted'}
                      onClick={() => toggleSharedCategory(issue)}
                      className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        selected
                          ? 'bg-mapu-navy text-white border-mapu-navy'
                          : 'bg-mapu-canvas text-mapu-navy border-mapu-border'
                      }`}
                    >
                      {issue}
                    </button>
                  );
                })}
              </div>
              <textarea
                rows={2}
                disabled={visit.status === 'submitted'}
                value={sharedIssues.notes || ''}
                onChange={(e) =>
                  setSharedIssues((prev) => ({ ...prev, notes: e.target.value }))
                }
                placeholder="Additional booth issue notes (optional)"
                className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
              />
            </section>

            {/* Optional Family Feedback */}
            <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-3">
              <h3 className="text-sm font-bold text-mapu-navy">
                Optional Family Feedback
              </h3>
              <textarea
                rows={2}
                disabled={visit.status === 'submitted'}
                value={feedback.comments || ''}
                onChange={(e) =>
                  setFeedback((prev) => ({ ...prev, comments: e.target.value }))
                }
                placeholder="Family comments (optional)"
                className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
              />
              <textarea
                rows={2}
                disabled={visit.status === 'submitted'}
                value={feedback.suggestions || ''}
                onChange={(e) =>
                  setFeedback((prev) => ({ ...prev, suggestions: e.target.value }))
                }
                placeholder="Suggestions (optional)"
                className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
              />
              <label className="flex items-center gap-2 text-xs text-mapu-navy cursor-pointer">
                <input
                  type="checkbox"
                  disabled={visit.status === 'submitted'}
                  checked={feedback.follow_up_consent}
                  onChange={(e) =>
                    setFeedback((prev) => ({
                      ...prev,
                      follow_up_consent: e.target.checked,
                    }))
                  }
                  className="h-4 w-4 rounded border-mapu-border accent-mapu-navy"
                />
                <span>Family consents to follow-up contact (optional)</span>
              </label>
              {feedback.follow_up_consent && (
                <input
                  type="tel"
                  disabled={visit.status === 'submitted'}
                  value={feedback.contact_phone || ''}
                  onChange={(e) =>
                    setFeedback((prev) => ({ ...prev, contact_phone: e.target.value }))
                  }
                  placeholder="Optional phone number"
                  className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
                />
              )}
              <div className="pt-2 border-t border-mapu-border space-y-2">
                <label className="flex items-center gap-2 text-xs text-mapu-navy cursor-pointer">
                  <input
                    type="checkbox"
                    disabled={visit.status === 'submitted'}
                    checked={respondentNameConsent}
                    onChange={(e) => setRespondentNameConsent(e.target.checked)}
                    className="h-4 w-4 rounded border-mapu-border accent-mapu-navy"
                  />
                  <span>Respondent separately agrees to record their name (optional)</span>
                </label>
                {respondentNameConsent && (
                  <input
                    type="text"
                    disabled={visit.status === 'submitted'}
                    value={respondentName}
                    onChange={(e) => setRespondentName(e.target.value)}
                    placeholder="Optional respondent name"
                    className="w-full rounded-lg border border-mapu-border bg-mapu-canvas px-3 py-2 text-sm text-mapu-navy focus:bg-white focus:outline-none"
                  />
                )}
              </div>
            </section>

            {/* Optional Issue-Photo Evidence (Public Infrastructure Only) */}
            <section className="rounded-xl border border-mapu-border bg-white p-4 shadow-xs space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-mapu-navy inline-flex items-center gap-1.5">
                  <Camera className="w-4 h-4" />
                  <span>Optional Issue-Photo Evidence</span>
                </h3>
                <span className="text-[11px] text-mapu-muted">{photos.length} attached</span>
              </div>
              <p className="text-xs text-mapu-muted">
                Physical infrastructure and public-service issues only. No voters, faces, electoral
                IDs, or private interiors. EXIF metadata is stripped automatically.
              </p>
              {visit.status === 'draft' && (
                <>
                  <label className="flex items-start gap-2 text-xs text-mapu-navy cursor-pointer">
                    <input
                      type="checkbox"
                      checked={photoPurposeAck}
                      onChange={(e) => setPhotoPurposeAck(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-mapu-border accent-mapu-navy"
                    />
                    <span>
                      I confirm this photo shows a physical public-service/infrastructure issue only.
                    </span>
                  </label>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={!photoPurposeAck || uploadingPhoto}
                    onChange={(e) => void handlePhotoUpload(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-mapu-muted file:mr-3 file:rounded-lg file:border-0 file:bg-mapu-navy file:px-3 file:py-2 file:text-xs file:font-semibold file:text-white disabled:opacity-50"
                  />
                </>
              )}
              {photos.length > 0 && (
                <ul className="space-y-1 text-xs text-mapu-navy">
                  {photos.map((p) => (
                    <li
                      key={p.id}
                      className="flex items-center justify-between bg-mapu-canvas rounded-lg px-2.5 py-1.5"
                    >
                      <span className="truncate">{p.original_filename}</span>
                      <span className="text-[10px] text-emerald-700 font-semibold shrink-0">
                        EXIF stripped
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            {/* Sticky Bottom Action Bar */}
            {visit.status === 'draft' && (
              <div className="grid grid-cols-2 gap-2.5 pt-1">
                <button
                  type="button"
                  disabled={saving || submitting}
                  onClick={() => void persistFamilySurvey(false)}
                  className="survey-touch-target rounded-xl border border-mapu-navy bg-white px-4 py-3 text-sm font-bold text-mapu-navy flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  {saving ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Save className="w-4 h-4" />
                  )}
                  <span>{saving ? 'Saving…' : 'Save Draft'}</span>
                </button>
                <button
                  type="button"
                  disabled={saving || submitting || members.length === 0}
                  onClick={() => void persistFamilySurvey(true)}
                  className="survey-touch-target rounded-xl bg-mapu-navy px-4 py-3 text-sm font-bold text-white flex items-center justify-center gap-2 disabled:opacity-50"
                >
                  {submitting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Send className="w-4 h-4" />
                  )}
                  <span>{submitting ? 'Submitting…' : 'Submit Family'}</span>
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </SurveyorMobileShell>
  );
}
