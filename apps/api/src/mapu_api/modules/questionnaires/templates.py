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
    """Return the single-visit field form with optional free-text and controlled fields."""
    text_fields = [
        (
            "primary_problem",
            "1. What is the primary problem faced by this area/community?",
            1,
            1500,
        ),
        ("first_problem_to_solve", "2. Which problem should be solved first?", 2, 1000),
        ("leader_option_1", "3. Leader Option 1", 3, 200),
        ("leader_option_2", "3. Leader Option 2", 4, 200),
        ("community_self_described", "4. Community/caste (self-described)", 6, 200),
        ("node_influencer_1_name", "5. Node Influencer 1 — Name", 8, 200),
        ("node_influencer_1_phone", "5. Node Influencer 1 — Phone Number", 9, 32),
        (
            "local_institutions",
            "6. List relevant local institutions, organisations or public-service contact points and their role in this area.",
            10,
            1500,
        ),
        ("social_influencer_name", "7. Social Influencer — Name", 11, 200),
        ("social_influencer_phone", "7. Social Influencer — Phone Number", 12, 32),
        ("node_influencer_2_name", "8. Node Influencer 2 — Name", 13, 200),
        ("node_influencer_2_phone", "8. Node Influencer 2 — Phone Number", 14, 32),
    ]
    questions = [
        QuestionIn(
            question_key=key,
            prompt_text=prompt,
            question_type="short_structured",
            visit_stage="visit_1",
            display_order=order,
            is_required=False,
            validation_rules={"multiline": order in (1, 2, 10), "max_length": max_length},
            options=[],
        )
        for key, prompt, order, max_length in text_fields
    ]
    questions.extend(
        [
            QuestionIn(
                question_key="leader_is_among_options",
                prompt_text="3. Is our leader among these options?",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=5,
                is_required=False,
                options=_to_options(
                    (
                        ("yes", "Yes"),
                        ("no", "No"),
                        ("unknown", "Unknown"),
                        ("prefer_not_to_answer", "Prefer not to answer"),
                    )
                ),
            ),
            QuestionIn(
                question_key="local_government_support",
                prompt_text="4. How would you assess local government support?",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=7,
                is_required=False,
                options=_to_options(
                    (
                        ("with_government", "With Government"),
                        ("against_government", "Against Government"),
                        ("mixed_neutral", "Mixed / Neutral"),
                    )
                ),
            ),
            QuestionIn(
                question_key="surveyor_assessment",
                prompt_text="9. Surveyor Assessment",
                question_type="single_choice",
                visit_stage="visit_1",
                display_order=15,
                is_required=False,
                options=_to_options(
                    (
                        ("green", "GREEN"),
                        ("yellow_swap", "YELLOW (SWAP)"),
                        ("red", "RED"),
                    )
                ),
            ),
        ]
    )
    questions.sort(key=lambda q: q.display_order)
    return SurveyVersionCreateRequest(
        code=MANDREM_TEMPLATE_CODE,
        title="Mandrem Booth Field Survey (Optional Response Form)",
        description=(
            "Single-visit form. Every field is optional. The respondent name is collected only "
            "with a separate opt-in and is stored on the visit record."
        ),
        questions=questions,
    )
