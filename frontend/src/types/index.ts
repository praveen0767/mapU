export type UserRole = 'admin' | 'coordinator';

export interface AuthUser {
  id: number;
  fullName: string;
  email: string;
  role: UserRole;
}

export interface Area {
  id: number;
  area_name: string;
  description: string | null;
  created_at: string;
}

export interface HouseholdSummary {
  id: number;
  household_code: string;
  household_name: string;
  contact_number: string | null;
  address: string | null;
  area_id: number;
  area_name: string;
  created_at: string;
  assignment_id: number | null;
  coordinator_id: number | null;
  coordinator_name: string | null;
  visit1_id: number | null;
  visit1_status: 'draft' | 'submitted' | null;
  visit1_submitted_at: string | null;
  visit2_id: number | null;
  visit2_status: 'draft' | 'submitted' | null;
  visit2_submitted_at: string | null;
}

export interface QuestionOption {
  id: number;
  question_id: number;
  option_label: string;
  display_order: number;
}

export type QuestionType = 'single_choice' | 'multiple_choice' | 'yes_no' | 'short_text' | 'number';

export interface SurveyQuestion {
  id: number;
  survey_version_id: number;
  question_text: string;
  category: string;
  question_type: QuestionType;
  is_required: boolean;
  display_order: number;
  is_active: boolean;
  options: QuestionOption[];
  response?: {
    answerText: string | null;
    selectedOptions: Array<{ optionId: number; optionLabel: string }>;
  } | null;
}

export interface SurveyVersion {
  id: number;
  version_number: number;
  title: string;
  status: 'draft' | 'active' | 'archived';
  created_at: string;
  questionCount?: number;
  questions?: SurveyQuestion[];
}

export interface VisitRecord {
  id: number;
  household_id: number;
  household_code?: string;
  household_name?: string;
  area_name?: string;
  coordinator_id: number;
  coordinator_name?: string;
  survey_version_id: number;
  version_number?: number;
  survey_title?: string;
  visit_number: 1 | 2;
  status: 'draft' | 'submitted';
  notes: string | null;
  started_at: string;
  submitted_at: string | null;
  created_at: string;
  questions?: SurveyQuestion[];
}

export interface CoordinatorSummary {
  id: number;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
  assignedHouseholds: number;
  visit1Submitted: number;
  visit2Submitted: number;
  draftVisits: number;
}
