from datetime import datetime

import pytest
from sqlalchemy.exc import SQLAlchemyError

from conftest import all_records, register
from nlp_hub import create_app
from nlp_hub.extensions import db
from nlp_hub.history.service import make_snippet
from nlp_hub.modules.base import NLPModule


def analyse(client, text="I love this, it is wonderful.", name="sentiment"):
    return client.post(f"/api/{name}", json={"text": text})


@pytest.fixture
def user(client):
    register(client)
    return client


def test_analysis_is_saved(app, user):
    result = analyse(user).get_json()
    (record,) = all_records(app)
    assert record.feature == "sentiment"
    assert record.input_snippet == "I love this, it is wonderful."
    assert record.result == result
    assert isinstance(record.created_at, datetime)


def test_only_a_snippet_of_the_input_is_stored(app, user):
    analyse(user, "good\n\n   words " * 100)
    snippet = all_records(app)[0].input_snippet
    assert len(snippet) <= 200 and snippet.endswith("…") and "\n" not in snippet
    assert make_snippet("short text") == "short text"


def test_rejected_requests_are_not_saved(app, user):
    analyse(user, "   ")
    analyse(user, "too short", name="summarize")
    analyse(user, "hi", name="nothing")
    assert all_records(app) == []


def test_database_failure_does_not_block_the_analysis(app, user, monkeypatch):
    def fail():
        raise SQLAlchemyError("disk full")

    monkeypatch.setattr(db.session, "commit", fail)
    response = analyse(user)
    assert response.status_code == 200 and response.get_json()["label"] == "Positive"


def test_history_page_lists_newest_first(user):
    assert b"Nothing saved yet" in user.get("/history/").data
    analyse(user, "The first note.")
    analyse(user, "The second note.")
    page = user.get("/history/").get_data(as_text=True)
    assert page.index("The second note.") < page.index("The first note.")
    assert "2 saved analyses" in page


def test_user_text_is_escaped(user):
    analyse(user, "<script>alert('x')</script> is great")
    page = user.get("/history/").data
    assert b"<script>alert" not in page and b"&lt;script&gt;" in page


def test_delete_own_record(app, user):
    analyse(user)
    record_id = all_records(app)[0].id
    response = user.post(f"/history/{record_id}/delete", follow_redirects=True)
    assert b"Analysis deleted." in response.data
    assert all_records(app) == []


def test_users_cannot_see_or_delete_each_others_history(app, user):
    analyse(user, "A private note.")
    record_id = all_records(app)[0].id

    other = app.test_client()
    register(other, "ravi")
    assert b"A private note." not in other.get("/history/").data
    assert other.post(f"/history/{record_id}/delete").status_code == 404
    assert len(all_records(app)) == 1


@pytest.mark.parametrize("record_id", [999, 2**63 - 1, 2**70])
def test_deleting_a_missing_record_is_404(user, record_id):
    assert user.post(f"/history/{record_id}/delete").status_code == 404


def test_pagination(app, user):
    app.config["HISTORY_PER_PAGE"] = 2
    for number in range(3):
        analyse(user, f"Note number {number}.")
    first = user.get("/history/").data
    assert b"Page 1 of 2" in first and b"Note number 0." not in first
    assert b"Note number 0." in user.get("/history/?page=2").data

    # Deleting the only item on the last page goes back to a page that exists.
    oldest = all_records(app)[0].id
    response = user.post(f"/history/{oldest}/delete?page=2", follow_redirects=True)
    assert response.request.path == "/history/" and b"Note number 1." in response.data


@pytest.mark.parametrize("page", ["-5", "abc", str(10**30)])
def test_odd_page_numbers_do_not_crash(user, page):
    analyse(user)
    assert user.get(f"/history/?page={page}", follow_redirects=True).status_code == 200


# ---------- How each kind of result is shown ----------
class Fake(NLPModule):
    def __init__(self, name, result):
        self.name, self.title, self.description = name, name.title(), "Test module."
        self.result = result

    def run(self, text):
        return self.result


def test_history_shows_every_kind_of_result(base_config):
    fakes = {
        "summarize": Fake("summarize", {"summary": "Short version.", "original_words": 50,
                                        "summary_words": 2, "truncated": False}),
        "keywords": Fake("keywords", {"keywords": [{"term": "solar", "count": 3}]}),
        "classify": Fake("classify", {"category": "science",
                                      "scores": [{"label": "science", "score": 0.9}]}),
        "newfeature": Fake("newfeature", {"word_total": 7, "items": ["a"]}),
    }
    client = create_app(fakes, base_config).test_client()
    register(client)
    for name in fakes:
        assert analyse(client, "Some text.", name).status_code == 200
    page = client.get("/history/").get_data(as_text=True)
    for expected in ["Short version.", "solar", "science 90.0%", "Word total", "Newfeature"]:
        assert expected in page, expected


def test_history_survives_a_removed_module(base_config):
    app = create_app({"temp": Fake("temp", {"value": 1})}, base_config)
    client = app.test_client()
    register(client)
    analyse(client, "Some text.", "temp")
    app.extensions["nlp_modules"].clear()
    assert client.get("/history/").status_code == 200


# ---------- Sample text buttons ----------
def test_every_sample_text_works_with_its_module(modules):
    assert all(module.sample for module in modules.values())
    assert modules["sentiment"].run(modules["sentiment"].sample)["label"] == "Positive"
    assert modules["keywords"].run(modules["keywords"].sample)["keywords"]
    assert len(modules["summarize"].sample.split()) >= modules["summarize"].MIN_WORDS
