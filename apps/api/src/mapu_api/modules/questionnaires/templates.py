"""Approved non-personal community research questionnaire templates."""

from mapu_api.modules.questionnaires.schemas import (
    QuestionIn,
    QuestionOptionIn,
    SurveyVersionCreateRequest,
)

MANDREM_TEMPLATE_CODE = "MANDREM-COMM-RES"

APPROVED_ISSUE_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("roads_transportation", "Roads and transportation"),
    ("drinking_water", "Drinking water"),
    ("electricity", "Electricity"),
    ("healthcare", "Healthcare"),
    ("education", "Education"),
    ("sanitation", "Sanitation"),
    ("employment", "Employment"),
    ("housing", "Housing"),
    ("public_infrastructure", "Public infrastructure"),
    ("other", "Other"),
)


def _to_options(pairs: tuple[tuple[str, str], ...]) -> list[QuestionOptionIn]:
    return [
        QuestionOptionIn(
            option_code=code,
            option_label=label,
            display_order=idx,
        )
        for idx, (code, label) in enumerate(pairs, start=1)
    ]


def build_mandrem_community_research_template() -> SurveyVersionCreateRequest:
    """Return the Mandrem booth survey template with the 5 approved topics (6 items).

    Visit 1:
      1. Major booth issues (multiple choice)
      2. Booth people choices — 1st choice & 2nd choice (single choice, validated to differ)
    Visit 2:
      3. Node influencers — Name and Number (short structured)
      4. Politically active people in booth — Name and Number (short structured)
      5. Community with government and against government (single choice)
    """
    issue_options = _to_options(APPROVED_ISSUE_CATEGORIES)
    sentiment_options = _to_options(
        (
            ("with_government", "With Government"),
            ("against_government", "Against Government"),
            ("mixed_neutral", "Mixed / Neutral"),
        )
    )

    return SurveyVersionCreateRequest(
        code=MANDREM_TEMPLATE_CODE,
        title="Mandrem Booth Field Survey",
        description=(
            "Booth-level field survey for Mandrem AC-01 covering: "
            "(1) Major booth issues, (2) Booth people 1st & 2nd choices, "
            "(3) Node influencers (name & number), (4) Politically active people in booth "
            "(name & number), and (5) Community sentiment with/against government."
        ),
        questions=[
            QuestionIn(
                question_key="major_community_issues",
                prompt_text="1. Major booth issues",
                question_type="multiple_choice",
                visit_stage="visit_1",
                display_order=1,
                is_required=True,
                validation_rules={"min_selections": 1},
                options=issue_options,
            ),
            QuestionIn(
                question_key="first_priority_issue",
                prompt_text="2. Booth people choices — 1st choice",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=2,
                is_required=True,
                validation_rules=None,
                options=issue_options,
            ),
            QuestionIn(
                question_key="second_priority_issue",
                prompt_text="2. Booth people choices — 2nd choice",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=3,
                is_required=True,
                validation_rules={"must_differ_from": "first_priority_issue"},
                options=issue_options,
            ),
            QuestionIn(
                question_key="node_influencers",
                prompt_text="3. Node influencers — Name and Number",
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=4,
                is_required=True,
                validation_rules={"max_length": 200},
                options=[],
            ),
            QuestionIn(
                question_key="political_active_people",
                prompt_text="4. Political active people in booth — Name and Number",
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=5,
                is_required=True,
                validation_rules={"max_length": 200},
                options=[],
            ),
            QuestionIn(
                question_key="community_government_sentiment",
                prompt_text="5. Community with government and against government",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=6,
                is_required=True,
                validation_rules=None,
                options=sentiment_options,
            ),
            QuestionIn(
                question_key="voter_classification",
                prompt_text="6. Final Classification",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=7,
                is_required=True,
                validation_rules=None,
                options=[
                    QuestionOptionIn(
                        option_code="red",
                        option_label="Red — Will not vote for us",
                        display_order=1,
                    ),
                    QuestionOptionIn(
                        option_code="yellow",
                        option_label="Yellow — Swap",
                        display_order=2,
                    ),
                    QuestionOptionIn(
                        option_code="green",
                        option_label="Green — Our Voter",
                        display_order=3,
                    ),
                ],
            ),
        ],
    )


def build_mandrem_v4_revised_template() -> SurveyVersionCreateRequest:
    """Return the revised 8-question single-visit non-personal community & infrastructure survey.

    - Q1, Q2, Q5-Q8: manual multi-line text entry (no individual political preference or PII)
    - Q3: single select (First Priority / Second Priority)
    - Q4: single select (RED / YELLOW / GREEN issue urgency classification)
    - Q8 visible label: 'Community Groups & Local Activities' (SSG acronym undefined in docs)
    """
    return SurveyVersionCreateRequest(
        code=MANDREM_TEMPLATE_CODE,
        title="Mandrem Booth Field Survey (Revised Single-Visit)",
        description=(
            "Single-visit non-personal field survey covering major local problems, immediate "
            "priority, issue urgency classification, community participation, local institutions, "
            "public-service delivery, and community groups & local activities."
        ),
        questions=[
            QuestionIn(
                question_key="major_local_problems",
                prompt_text="What are the major problems affecting this booth or local area?",
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=1,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1500},
                options=[],
            ),
            QuestionIn(
                question_key="immediate_priority",
                prompt_text="Which one local issue should be addressed first?",
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=2,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1000},
                options=[],
            ),
            QuestionIn(
                question_key="issue_priority",
                prompt_text="What is the priority level of the issue identified above?",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=3,
                is_required=True,
                validation_rules=None,
                options=_to_options(
                    (
                        ("first_priority", "First Priority"),
                        ("second_priority", "Second Priority"),
                    )
                ),
            ),
            QuestionIn(
                question_key="issue_urgency",
                prompt_text="What is the current urgency status of this issue?",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=4,
                is_required=True,
                validation_rules=None,
                options=_to_options(
                    (
                        ("red", "RED — Urgent and unresolved; immediate attention needed."),
                        ("yellow", "YELLOW — Requires attention or follow-up."),
                        ("green", "GREEN — Resolved or currently low urgency."),
                    )
                ),
            ),
            QuestionIn(
                question_key="community_participation",
                prompt_text=(
                    "Describe relevant community participation or local volunteer activity in this area."
                ),
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=5,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1500},
                options=[],
            ),
            QuestionIn(
                question_key="local_institutions",
                prompt_text=(
                    "List relevant local institutions, organisations or public-service contact "
                    "points and their role in this area."
                ),
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=6,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1500},
                options=[],
            ),
            QuestionIn(
                question_key="public_service_delivery",
                prompt_text=(
                    "Describe how the relevant public service is currently functioning in this "
                    "area, including any gaps residents report."
                ),
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=7,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1500},
                options=[],
            ),
            QuestionIn(
                question_key="community_groups_ssg",
                prompt_text=(
                    "Community Groups & Local Activities: Describe relevant community groups, "
                    "local activities or SSG-related organisations in this area."
                ),
                question_type="short_structured",
                visit_stage="visit_1",
                display_order=8,
                is_required=True,
                validation_rules={"multiline": True, "max_length": 1500},
                options=[],
            ),
        ],
    )
