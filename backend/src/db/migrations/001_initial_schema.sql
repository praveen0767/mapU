-- FieldPulse Initial Relational Schema (SQLite)

CREATE TABLE IF NOT EXISTS schema_migrations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  filename TEXT NOT NULL UNIQUE,
  applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin', 'coordinator')),
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS areas (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  area_name TEXT NOT NULL UNIQUE,
  description TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS households (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  household_code TEXT NOT NULL UNIQUE,
  household_name TEXT NOT NULL,
  contact_number TEXT,
  address TEXT,
  area_id INTEGER NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (area_id) REFERENCES areas(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS household_assignments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  household_id INTEGER NOT NULL,
  coordinator_id INTEGER NOT NULL,
  assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
  ended_at TEXT,
  FOREIGN KEY (household_id) REFERENCES households(id) ON DELETE CASCADE,
  FOREIGN KEY (coordinator_id) REFERENCES users(id) ON DELETE RESTRICT
);

-- At most one active assignment per household
CREATE UNIQUE INDEX IF NOT EXISTS idx_active_household_assignment
  ON household_assignments(household_id)
  WHERE ended_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_assignments_coordinator
  ON household_assignments(coordinator_id, ended_at);

CREATE TABLE IF NOT EXISTS survey_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_number INTEGER NOT NULL UNIQUE,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'archived')),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  survey_version_id INTEGER NOT NULL,
  question_text TEXT NOT NULL,
  category TEXT NOT NULL,
  question_type TEXT NOT NULL CHECK (question_type IN ('single_choice', 'multiple_choice', 'yes_no', 'short_text', 'number')),
  is_required INTEGER NOT NULL DEFAULT 1 CHECK (is_required IN (0, 1)),
  display_order INTEGER NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
  FOREIGN KEY (survey_version_id) REFERENCES survey_versions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_questions_version_order
  ON questions(survey_version_id, display_order);

CREATE TABLE IF NOT EXISTS question_options (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  question_id INTEGER NOT NULL,
  option_label TEXT NOT NULL,
  display_order INTEGER NOT NULL,
  FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_question_options_question
  ON question_options(question_id, display_order);

CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  household_id INTEGER NOT NULL,
  coordinator_id INTEGER NOT NULL,
  survey_version_id INTEGER NOT NULL,
  visit_number INTEGER NOT NULL CHECK (visit_number IN (1, 2)),
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'submitted')),
  notes TEXT,
  started_at TEXT NOT NULL DEFAULT (datetime('now')),
  submitted_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (household_id, visit_number),
  FOREIGN KEY (household_id) REFERENCES households(id) ON DELETE CASCADE,
  FOREIGN KEY (coordinator_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY (survey_version_id) REFERENCES survey_versions(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_visits_household
  ON visits(household_id, visit_number);

CREATE INDEX IF NOT EXISTS idx_visits_coordinator_status
  ON visits(coordinator_id, status);

CREATE INDEX IF NOT EXISTS idx_visits_submitted_at
  ON visits(submitted_at);

CREATE TABLE IF NOT EXISTS responses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  visit_id INTEGER NOT NULL,
  question_id INTEGER NOT NULL,
  answer_text TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (visit_id, question_id),
  FOREIGN KEY (visit_id) REFERENCES visits(id) ON DELETE CASCADE,
  FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_responses_visit
  ON responses(visit_id);

CREATE TABLE IF NOT EXISTS response_selected_options (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  response_id INTEGER NOT NULL,
  option_id INTEGER NOT NULL,
  UNIQUE (response_id, option_id),
  FOREIGN KEY (response_id) REFERENCES responses(id) ON DELETE CASCADE,
  FOREIGN KEY (option_id) REFERENCES question_options(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_rso_option
  ON response_selected_options(option_id);

CREATE INDEX IF NOT EXISTS idx_households_area
  ON households(area_id);

-- Reporting Views for Analytics & Future Inventory / Strategy Modules

CREATE VIEW IF NOT EXISTS v_household_status AS
SELECT
  h.id AS household_id,
  h.household_code,
  h.household_name,
  h.area_id,
  a.area_name,
  ha.coordinator_id,
  u.full_name AS coordinator_name,
  v1.id AS visit1_id,
  v1.status AS visit1_status,
  v1.submitted_at AS visit1_submitted_at,
  v2.id AS visit2_id,
  v2.status AS visit2_status,
  v2.submitted_at AS visit2_submitted_at
FROM households h
JOIN areas a ON a.id = h.area_id
LEFT JOIN household_assignments ha ON ha.household_id = h.id AND ha.ended_at IS NULL
LEFT JOIN users u ON u.id = ha.coordinator_id
LEFT JOIN visits v1 ON v1.household_id = h.id AND v1.visit_number = 1
LEFT JOIN visits v2 ON v2.household_id = h.id AND v2.visit_number = 2;

CREATE VIEW IF NOT EXISTS v_submitted_option_responses AS
SELECT
  v.id AS visit_id,
  v.household_id,
  h.area_id,
  v.coordinator_id,
  v.visit_number,
  v.submitted_at,
  q.id AS question_id,
  q.category,
  q.question_text,
  q.question_type,
  qo.id AS option_id,
  qo.option_label
FROM visits v
JOIN households h ON h.id = v.household_id
JOIN responses r ON r.visit_id = v.id
JOIN questions q ON q.id = r.question_id
JOIN response_selected_options rso ON rso.response_id = r.id
JOIN question_options qo ON qo.id = rso.option_id
WHERE v.status = 'submitted';
