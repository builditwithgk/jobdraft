import pytest

from jobdraft import checks, letter, wording
from jobdraft.llm.schemas import DynamicLetter, FactFit
from jobdraft.settings import LetterSettings

FACTS = [
    "I rebuilt a nightly batch pipeline in Python and Spark, cutting its run time by 80%.",
    "I designed an event pipeline on Kafka that handles 20 million events a day.",
    "I led the AI enablement programme for four product teams.",
    "I mentor two junior engineers and run our weekly design review.",
]
POSTING = letter.Posting(
    title="Data Engineer", company="Northwind", contact_name="Priya Nair", seen_on="",
    text="We need ownership of batch and streaming data pipelines in Python and Spark.",
)


def settings(**values) -> LetterSettings:
    return LetterSettings(facts=FACTS, your_name="Sam Rivera", signature="Sam Rivera", **values)


def reply(opening="It asks for ownership of batch and streaming data pipelines.", fits=((1, 3), (2, 2))):
    return DynamicLetter(opening=opening, fits=[FactFit(fact=n, fit=f, asks="data pipelines") for n, f in fits])


def build(model_reply, **values):
    return letter.build(settings(**values), POSTING, lambda _feedback: model_reply)


def test_facts_arrive_word_for_word():
    body = build(reply()).body
    assert FACTS[0] in body and FACTS[1] in body and FACTS[3] not in body


def test_layout_and_first_sentence_claim_no_source():
    body = build(reply(), note="I can start in May.", postscript="P.S. Hello.").body
    parts = body.split("\n\n")
    assert parts[0] == "Hi Priya,"
    assert parts[1].startswith("I came across your posting for the Data Engineer role. It asks for")
    assert parts[2].endswith("I can start in May.")
    assert parts[-2:] == ["Sam Rivera", "P.S. Hello."]


def test_source_is_named_only_when_given():
    assert letter.first_sentence(settings(), "Analyst", "LinkedIn").endswith("role on LinkedIn.")
    assert letter.first_sentence(settings(), "", "") == "I came across your posting."


@pytest.mark.parametrize(
    "name, greeting",
    [("Priya Nair", "Hi Priya,"), ("Dr. LEE WONG", "Hi Lee,"), ("HR Team", "Hi,"), ("", "Hi,"),
     ("Talent Acquisition", "Hi,")],
)
def test_greeting_only_uses_a_persons_name(name, greeting):
    assert letter.greeting_for(settings(), name) == greeting


def test_braces_typed_by_the_user_do_not_break_the_letter():
    custom = settings(greeting_named="Hello {name} {oops},")
    assert letter.greeting_for(custom, "Priya") == "Hello Priya {oops},"


def test_best_rating_goes_first_and_missing_facts_are_ignored():
    fits = [FactFit(fact=2, fit=2), FactFit(fact=1, fit=3), FactFit(fact=9, fit=3)]
    assert letter.choose_picks(fits, FACTS) == [1, 2]


def test_second_fact_covers_a_theme_of_the_title():
    fits = [FactFit(fact=4, fit=3), FactFit(fact=1, fit=3), FactFit(fact=3, fit=2)]
    assert letter.choose_picks(fits, FACTS, "Head of AI") == [1, 3]


def test_two_facts_making_one_claim_are_not_both_used():
    facts = ["I ran an 8 million portfolio and a 140 person team.",
             "I ran the 140 person team and its 8 million portfolio."]
    assert letter.choose_picks([FactFit(fact=1, fit=3), FactFit(fact=2, fit=3)], facts) == [1]


def test_only_weakly_related_facts_give_the_single_best():
    assert letter.choose_picks([FactFit(fact=2, fit=1), FactFit(fact=4, fit=0)], FACTS) == [2]


def test_an_invented_figure_gets_one_retry_then_is_dropped():
    seen = []

    def ask(feedback):
        seen.append(feedback)
        return reply(opening="It asks for 500 pipelines in Rust and COBOL.")

    result = letter.build(settings(), POSTING, ask)
    assert len(seen) == 2 and "500" in " ".join(seen[1])
    assert "500" not in result.body and "COBOL" not in result.body
    assert "I am applying for it." in result.body
    assert any("Left out the opening" in note for note in result.notes)


def test_the_model_cannot_speak_as_you():
    result = build(reply(opening="I have run 12 teams. It asks for data pipelines."))
    assert "12 teams" not in result.body and "It asks for data pipelines." in result.body


def test_no_pick_still_gives_one_fact_and_says_so():
    result = build(reply(fits=()))
    assert FACTS[0] in result.body and any("first one" in note for note in result.notes)


def test_word_limit_drops_the_second_fact():
    result = build(reply(), max_words=60, closing=" ".join(["word"] * 30))
    assert FACTS[0] in result.body and FACTS[1] not in result.body


def test_number_of_sentences_about_the_posting_is_enforced():
    two = "It asks for data pipelines. It also asks for streaming work."
    assert "also asks" not in build(reply(opening=two), asks_sentences=1).body
    assert "It asks" not in build(reply(opening=two), asks_sentences=0).body


@pytest.mark.parametrize(
    "text, subject",
    [("Please mention DATA-42 in the subject line.", "DATA-42"),
     ("Email jobs@x.example. Subject: Senior Analyst", "Senior Analyst"),
     ("Mention your current salary in the subject line", None),
     ("No instructions here.", None)],
)
def test_subject_a_posting_asks_for(text, subject):
    assert letter.required_subject(text) == subject


def test_subject_template_leaves_no_dangling_separator():
    posting = letter.Posting(title="Analyst")
    assert letter.subject_for(settings(subject="{role} - {company}"), posting, "") == "Analyst"
    assert letter.subject_for(settings(subject="{role} - {name}"), posting, "") == "Analyst - Sam Rivera"


def test_asked_details_are_reported_not_invented():
    text = "Please share your current salary and notice period."
    assert letter.asked_details(text, "Hello") == ["current salary", "notice period"]
    assert letter.asked_details(text, "My notice is one month; current salary on request.") == []


def test_wording_check_warns_and_allows_acronyms_from_the_posting():
    warnings = wording.review("Hi", "Act now! GREAT! KAFKA", known_text="KAFKA")
    text = " ".join(warnings)
    assert "act now" in text and "GREAT" in text and "KAFKA" not in text


def test_a_phrase_the_posting_never_uses_is_flagged():
    problems = checks.check_dynamic("", [(1, "quantum blockchain wizardry")], FACTS, "", POSTING.text)
    assert problems and problems[0].label == "Ask 1"
