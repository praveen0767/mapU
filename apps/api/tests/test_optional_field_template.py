from mapu_api.modules.questionnaires.service import validate_questions_payload
from mapu_api.modules.questionnaires.templates import build_mandrem_v4_revised_template


def test_revised_mandrem_template_keeps_every_field_optional_and_separate() -> None:
    template = build_mandrem_v4_revised_template()
    errors, _warnings = validate_questions_payload(template.questions)

    assert errors == []
    assert len(template.questions) == 15
    assert all(question.is_required is False for question in template.questions)

    questions = {question.question_key: question for question in template.questions}
    assert questions["primary_problem"].question_type == "short_structured"
    assert questions["first_problem_to_solve"].question_type == "short_structured"
    assert questions["leader_option_1"].question_type == "short_structured"
    assert questions["leader_option_2"].question_type == "short_structured"
    assert questions["node_influencer_1_phone"].question_type == "short_structured"
    assert questions["social_influencer_phone"].question_type == "short_structured"
    assert questions["node_influencer_2_phone"].question_type == "short_structured"
    assert questions["local_institutions"].prompt_text.startswith(
        "6. List relevant local institutions"
    )
    assert {option.option_code for option in questions["surveyor_assessment"].options} == {
        "green",
        "yellow_swap",
        "red",
    }
