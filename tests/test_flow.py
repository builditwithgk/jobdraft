import pytest

from jobdraft import db
from jobdraft.constants import NOTICE_VERSION
from jobdraft.demo import samples
from jobdraft.flow import FlowError, image_type, unsupported_figures
from jobdraft.settings import Settings

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def usage(app, job_id):
    with db.session(app.home.db_path) as conn:
        return db.job_usage(conn, job_id)


def test_paste_scores_the_job_and_counts_the_cost(app, model, posting):
    job_id, duplicate = app.add_job(posting, seen_on="a job board")
    assert not duplicate and app.job(job_id)["status"] == "scored"
    assert [kind for kind, _ in model.calls] == ["extract", "score"]
    spent = usage(app, job_id)
    assert spent["calls"] == 2 and spent["tokens"] == 2200 and spent["cost"] == pytest.approx(0.0003)


def test_the_same_job_twice_is_one_entry(app, posting):
    first, _ = app.add_job(posting)
    again, duplicate = app.add_job(posting)
    assert duplicate and again == first


def test_your_location_lists_decide_the_location_score(app, posting):
    settings = app.settings()
    settings.preferences.excluded = ["Berlin"]
    app.home.save(settings)
    job_id, _ = app.add_job(posting)
    with db.session(app.home.db_path) as conn:
        assert db.get_score(conn, job_id)["dimensions"]["location_fit"]["score"] == 0


def test_an_address_the_model_invented_is_not_used(app, model, posting):
    model.replies["extract"] = [{**samples.JOBS[0]["extract"], "contact_email": "ceo@elsewhere.example",
                                 "apply_url": "https://elsewhere.example/x"}]
    job_id, _ = app.add_job(posting)
    job = app.job(job_id)
    assert job["contact_email"] == "priya.nair@northwind.example" and job["apply_url"] is None


def test_each_provider_gets_only_its_own_key(app, model, posting):
    settings = app.settings()
    settings.model.preset = "deepseek"
    app.home.save(settings)
    with pytest.raises(FlowError):
        app.add_job(posting)
    assert model.connections == []
    app.home.set_bound_secret("api_key:deepseek", "other-key", "https://api.deepseek.com")
    app.add_job(posting)
    assert {c.api_key for c in model.connections} == {"other-key"}


def test_a_key_is_not_used_with_another_address(app, model, posting):
    settings = app.settings()
    settings.model.base_url = "https://elsewhere.example/v1"
    app.home.save(settings)  # as if the file were edited by hand
    with pytest.raises(FlowError):
        app.add_job(posting)
    assert model.connections == []


def test_a_failed_score_keeps_the_job_for_review(app, model, posting):
    model.replies["score"] = [None]
    job_id, _ = app.add_job(posting)
    assert app.job(job_id)["status"] == "needs_review"
    assert usage(app, job_id)["calls"] == 3  # one extract, two failed attempts


def test_screenshot_is_transcribed_then_scored(app, model):
    job_id, _ = app.add_job(image=PNG)
    assert app.job(job_id)["source"] == "screenshot"
    assert [kind for kind, _ in model.calls] == ["screenshot", "extract", "score"]


def test_other_files_are_refused_before_any_model_call(app, model):
    with pytest.raises(FlowError):
        app.add_job(image=b"GIF89a....")
    with pytest.raises(FlowError):
        app.add_job("too short")
    assert model.calls == []


@pytest.mark.parametrize(
    "data, kind", [(PNG, "image/png"), (b"\xff\xd8\xff\x00", "image/jpeg"),
                   (b"RIFF0000WEBPxx", "image/webp"), (b"<svg/>", None)],
)
def test_image_type_comes_from_the_bytes(data, kind):
    assert image_type(data) == kind


def test_letter_is_saved_with_the_contact(app, posting):
    job_id, _ = app.add_job(posting)
    app.write_letter(job_id, "a job board")
    with db.session(app.home.db_path) as conn:
        draft = db.latest_draft(conn, job_id)
    assert draft["to_address"] == "priya.nair@northwind.example"
    assert "on a job board" in draft["body"] and samples.FACTS[0] in draft["body"]


def test_a_letter_needs_approved_facts(app, posting, model):
    job_id, _ = app.add_job(posting)
    settings = app.settings()
    settings.letter.facts = settings.letter.facts[:2]
    app.home.save(settings)
    with pytest.raises(FlowError, match="at least 3"):
        app.write_letter(job_id)


def test_uploading_a_resume_fills_empty_settings(home, model):
    from jobdraft.flow import App

    settings = Settings()
    settings.accepted_notice = NOTICE_VERSION
    home.save(settings)
    home.set_bound_secret("api_key:openai", "k", "https://api.openai.com/v1")
    app = App(home, client_factory=model)
    app.save_resume("C:\\folder\\My Resume.txt", samples.RESUME.encode())
    settings = app.settings()
    assert settings.resume_name == "My Resume.txt" and settings.letter.your_name == "Sam Rivera"
    assert app.missing_setup() == []


def test_suggested_figures_not_in_the_resume_are_marked(app, model):
    model.replies["facts"] = [{"facts": ["I cut costs by 30%.", "I cut costs by 95%."]}]
    assert [odd for _, odd in app.suggest_facts()] == [[], ["95"]]
    assert unsupported_figures("I handled 20,000 users", "20000 users") == []
