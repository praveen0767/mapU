import path from 'path';
import { fileURLToPath } from 'url';
import bcrypt from 'bcryptjs';
import { getDb, closeDb } from './connection.js';
import { runMigrations } from './migrate.js';

const __filename = fileURLToPath(import.meta.url);

interface SeedQuestion {
  text: string;
  category: string;
  type: 'single_choice' | 'multiple_choice' | 'yes_no' | 'short_text' | 'number';
  required: boolean;
  options?: string[];
}

const SAMPLE_QUESTIONS: SeedQuestion[] = [
  {
    text: 'Have you heard about our product or service?',
    category: 'Awareness',
    type: 'yes_no',
    required: true,
    options: ['Yes', 'No'],
  },
  {
    text: 'Are you currently using our product or a similar product?',
    category: 'Product Usage',
    type: 'yes_no',
    required: true,
    options: ['Yes', 'No'],
  },
  {
    text: 'How frequently do you use this type of product or service?',
    category: 'Product Usage',
    type: 'single_choice',
    required: true,
    options: ['Daily', 'Several times a week', 'Weekly', 'Rarely', 'Not using yet'],
  },
  {
    text: 'What is your primary requirement?',
    category: 'Requirements',
    type: 'single_choice',
    required: true,
    options: [
      'Everyday household reliability',
      'Lower monthly cost',
      'Time savings & convenience',
      'Better local availability',
      'Family-size value pack',
    ],
  },
  {
    text: 'What is the biggest problem you currently face?',
    category: 'Problems',
    type: 'single_choice',
    required: true,
    options: [
      'Occasional stock-outs nearby',
      'Price sensitivity',
      'Inconsistent quality',
      'Packaging damage',
      'No major issues',
    ],
  },
  {
    text: 'What difficulties do you experience with existing solutions? (Select all that apply)',
    category: 'Problems',
    type: 'multiple_choice',
    required: false,
    options: [
      'Hard to find in local stores',
      'High cost per unit',
      'Unclear usage instructions',
      'Delayed customer support',
      'Short shelf life / storage issues',
      'None reported',
    ],
  },
  {
    text: 'What is the most important feature you expect?',
    category: 'Features',
    type: 'single_choice',
    required: true,
    options: [
      'Consistent quality',
      'Resealable / durable packaging',
      'Affordable pricing',
      'Easy availability at local shops',
    ],
  },
  {
    text: 'Which product or service benefit matters most to you? (Select all that apply)',
    category: 'Benefits',
    type: 'multiple_choice',
    required: true,
    options: [
      'Cost savings',
      'Time efficiency',
      'Reliability & durability',
      'Ease of use',
      'Local availability',
      'Eco-friendly design',
    ],
  },
  {
    text: 'How satisfied are you with your current solution?',
    category: 'Satisfaction',
    type: 'single_choice',
    required: true,
    options: ['Very Satisfied', 'Satisfied', 'Neutral', 'Dissatisfied', 'Very Dissatisfied'],
  },
  {
    text: 'What improvements would you like to see?',
    category: 'Improvements',
    type: 'single_choice',
    required: false,
    options: [
      'More pack size options',
      'Better pricing / combo offers',
      'Faster restocking in local stores',
      'Clearer instructions',
      'No changes needed',
    ],
  },
  {
    text: 'What is your preferred price or spending range?',
    category: 'Pricing',
    type: 'single_choice',
    required: true,
    options: ['Under $5', '$5 – $8', '$8 – $12', 'Above $12'],
  },
  {
    text: 'Would you recommend this product or service to others?',
    category: 'Satisfaction',
    type: 'yes_no',
    required: true,
    options: ['Yes', 'No'],
  },
  {
    text: 'What additional service or feature would be valuable?',
    category: 'Features',
    type: 'single_choice',
    required: false,
    options: [
      'Monthly doorstep delivery',
      'Refill pouch option',
      'WhatsApp / phone support',
      'Loyalty discounts',
      'None',
    ],
  },
  {
    text: 'On a scale of 1 to 10, what measurable benefit or value have you experienced?',
    category: 'Demand Signal',
    type: 'number',
    required: false,
  },
  {
    text: 'Is there anything else you would like to share?',
    category: 'Feedback',
    type: 'short_text',
    required: false,
  },
];

export function seedDatabase(): void {
  runMigrations();
  const db = getDb();

  const existingUsers = db.prepare('SELECT COUNT(*) AS count FROM users').get() as { count: number };
  if (existingUsers.count > 0) {
    console.log('[seed] Database already contains users; skipping seed.');
    return;
  }

  console.log('[seed] Seeding mapU demonstration dataset...');

  const tx = db.transaction(() => {
    // 1. Users (1 Admin, 2 Coordinators)
    const adminHash = bcrypt.hashSync('Admin123!', 10);
    const coordHash = bcrypt.hashSync('Coord123!', 10);

    const insertUser = db.prepare(
      'INSERT INTO users (full_name, email, password_hash, role, is_active) VALUES (?, ?, ?, ?, 1)'
    );
    insertUser.run('Alex Morgan', 'admin@mapu.local', adminHash, 'admin');
    const coord1 = insertUser.run('Priya Nair', 'coordinator1@mapu.local', coordHash, 'coordinator');
    const coord2 = insertUser.run('Marcus Bennett', 'coordinator2@mapu.local', coordHash, 'coordinator');

    const coord1Id = Number(coord1.lastInsertRowid);
    const coord2Id = Number(coord2.lastInsertRowid);

    // 2. Areas (3 Sample Areas)
    const insertArea = db.prepare('INSERT INTO areas (area_name, description) VALUES (?, ?)');
    const area1 = insertArea.run('Northgate Sector', 'High-density residential blocks near Northgate Market');
    const area2 = insertArea.run('Riverview Colony', 'Suburban family housing along the eastern canal');
    const area3 = insertArea.run('Greenpark Enclave', 'Mixed-income apartments and townhomes');

    const areaIds = [
      Number(area1.lastInsertRowid),
      Number(area2.lastInsertRowid),
      Number(area3.lastInsertRowid),
    ];

    // 3. Survey Version 1 + 15 Questions + Options
    const svRes = db
      .prepare("INSERT INTO survey_versions (version_number, title, status) VALUES (1, 'Household Product & Feedback Survey v1', 'active')")
      .run();
    const surveyVersionId = Number(svRes.lastInsertRowid);

    const insertQuestion = db.prepare(
      `INSERT INTO questions (survey_version_id, question_text, category, question_type, is_required, display_order, is_active)
       VALUES (?, ?, ?, ?, ?, ?, 1)`
    );
    const insertOption = db.prepare(
      'INSERT INTO question_options (question_id, option_label, display_order) VALUES (?, ?, ?)'
    );

    const questionMeta: Array<{
      id: number;
      type: SeedQuestion['type'];
      options: Array<{ id: number; label: string }>;
    }> = [];

    SAMPLE_QUESTIONS.forEach((q, idx) => {
      const qRes = insertQuestion.run(
        surveyVersionId,
        q.text,
        q.category,
        q.type,
        q.required ? 1 : 0,
        idx + 1
      );
      const qId = Number(qRes.lastInsertRowid);
      const opts: Array<{ id: number; label: string }> = [];
      if (q.options) {
        q.options.forEach((optLabel, oIdx) => {
          const oRes = insertOption.run(qId, optLabel, oIdx + 1);
          opts.push({ id: Number(oRes.lastInsertRowid), label: optLabel });
        });
      }
      questionMeta.push({ id: qId, type: q.type, options: opts });
    });

    // 4. 20 Synthetic Households
    const householdNames = [
      'Sharma Residence', 'Patel Family', 'Carter Household', 'Rivera Home', 'Nguyen Family',
      'Thompson Residence', 'Das Household', 'Kim Family', 'Okafor Home', 'Lopez Residence',
      'Miller Family', 'Rao Household', 'Chen Home', 'Garcia Residence', 'Walker Family',
      'Mehta Household', 'Silva Home', 'Brooks Residence', 'Ali Family', 'Kulkarni Home',
    ];

    const streets = [
      'Maple Lane', 'Oakwood Street', 'Canal Road', 'Cedar Avenue', 'Market Cross',
      'Parkside Drive', 'Elm Court', 'Riverbank Way', 'Station Road', 'Garden Row',
    ];

    const insertHousehold = db.prepare(
      `INSERT INTO households (household_code, household_name, contact_number, address, area_id)
       VALUES (?, ?, ?, ?, ?)`
    );
    const insertAssignment = db.prepare(
      'INSERT INTO household_assignments (household_id, coordinator_id) VALUES (?, ?)'
    );

    const householdIds: Array<{ id: number; coordId: number; index: number }> = [];

    for (let i = 0; i < 20; i++) {
      const code = `HH-${1001 + i}`;
      const name = householdNames[i];
      const contact = i % 4 === 0 ? null : `555-01${String(10 + i).padStart(2, '0')}`;
      const address = i % 5 === 0 ? null : `${12 + i * 3} ${streets[i % streets.length]}, Block ${String.fromCharCode(65 + (i % 4))}`;
      const areaId = areaIds[i % areaIds.length];
      const coordId = i < 11 ? coord1Id : coord2Id;

      const hRes = insertHousehold.run(code, name, contact, address, areaId);
      const hId = Number(hRes.lastInsertRowid);
      insertAssignment.run(hId, coordId);
      householdIds.push({ id: hId, coordId, index: i });
    }

    // 5. Visits & Responses
    const insertVisit = db.prepare(
      `INSERT INTO visits (household_id, coordinator_id, survey_version_id, visit_number, status, notes, started_at, submitted_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
    );
    const insertResponse = db.prepare(
      'INSERT INTO responses (visit_id, question_id, answer_text) VALUES (?, ?, ?)'
    );
    const insertSelectedOption = db.prepare(
      'INSERT INTO response_selected_options (response_id, option_id) VALUES (?, ?)'
    );

    const feedbackSamples = [
      'Would like a family-size refill pouch at local stores.',
      'Very happy with quality; price is slightly high for weekly use.',
      'Neighbors asked where to buy the medium pack.',
      'Packaging seal was great, easy to store in kitchen.',
      'Store near Block B ran out of stock last weekend.',
      'Prefer clearer measurement scoop inside the pack.',
    ];

    const populateVisitAnswers = (visitId: number, seedOffset: number, isVisit2: boolean) => {
      questionMeta.forEach((qm, qIdx) => {
        if (qm.type === 'yes_no' || qm.type === 'single_choice') {
          const optIdx = (seedOffset + qIdx + (isVisit2 ? 1 : 0)) % qm.options.length;
          const chosen =
            qIdx === 0 || qIdx === 1 || qIdx === 11
              ? qm.options[(seedOffset + qIdx) % 5 === 0 ? 1 : 0]
              : qm.options[optIdx];
          const rRes = insertResponse.run(visitId, qm.id, null);
          insertSelectedOption.run(Number(rRes.lastInsertRowid), chosen.id);
        } else if (qm.type === 'multiple_choice') {
          const rRes = insertResponse.run(visitId, qm.id, null);
          const rId = Number(rRes.lastInsertRowid);
          const firstIdx = (seedOffset + qIdx) % qm.options.length;
          const secondIdx = (seedOffset + qIdx + 2) % qm.options.length;
          insertSelectedOption.run(rId, qm.options[firstIdx].id);
          if (secondIdx !== firstIdx) {
            insertSelectedOption.run(rId, qm.options[secondIdx].id);
          }
        } else if (qm.type === 'number') {
          const score = 6 + ((seedOffset + (isVisit2 ? 2 : 0)) % 5);
          insertResponse.run(visitId, qm.id, String(Math.min(10, score)));
        } else if (qm.type === 'short_text') {
          const note = feedbackSamples[(seedOffset + (isVisit2 ? 1 : 0)) % feedbackSamples.length];
          insertResponse.run(visitId, qm.id, note);
        }
      });
    };

    const daysAgoIso = (days: number) => {
      const d = new Date(Date.now() - days * 86400_000);
      return d.toISOString().replace('T', ' ').slice(0, 19);
    };

    householdIds.forEach(({ id: hId, coordId, index }) => {
      if (index <= 5) {
        const v1 = insertVisit.run(
          hId, coordId, surveyVersionId, 1, 'submitted',
          'Initial baseline visit completed smoothly.',
          daysAgoIso(18 - index), daysAgoIso(18 - index)
        );
        populateVisitAnswers(Number(v1.lastInsertRowid), index, false);

        const v2 = insertVisit.run(
          hId, coordId, surveyVersionId, 2, 'submitted',
          'Follow-up visit completed; household reported improved familiarity.',
          daysAgoIso(6 - index), daysAgoIso(6 - index)
        );
        populateVisitAnswers(Number(v2.lastInsertRowid), index + 3, true);
      } else if (index <= 11) {
        const v1 = insertVisit.run(
          hId, coordId, surveyVersionId, 1, 'submitted',
          'First visit completed.',
          daysAgoIso(12 - (index - 6)), daysAgoIso(12 - (index - 6))
        );
        populateVisitAnswers(Number(v1.lastInsertRowid), index, false);
      } else if (index <= 13) {
        const v1 = insertVisit.run(
          hId, coordId, surveyVersionId, 1, 'submitted',
          'First visit completed.',
          daysAgoIso(9 - (index - 12)), daysAgoIso(9 - (index - 12))
        );
        populateVisitAnswers(Number(v1.lastInsertRowid), index, false);

        const v2 = insertVisit.run(
          hId, coordId, surveyVersionId, 2, 'draft',
          'Started follow-up, resident asked to finish later.',
          daysAgoIso(1), null
        );
        const rRes = insertResponse.run(Number(v2.lastInsertRowid), questionMeta[0].id, null);
        insertSelectedOption.run(Number(rRes.lastInsertRowid), questionMeta[0].options[0].id);
      } else if (index <= 15) {
        const v1 = insertVisit.run(
          hId, coordId, surveyVersionId, 1, 'draft',
          'Draft started during morning round.',
          daysAgoIso(2), null
        );
        const rRes = insertResponse.run(Number(v1.lastInsertRowid), questionMeta[0].id, null);
        insertSelectedOption.run(Number(rRes.lastInsertRowid), questionMeta[0].options[0].id);
      }
    });
  });

  tx();
  console.log('[seed] Seed completed successfully.');
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  seedDatabase();
  closeDb();
}
