import pytest

from app.db import connect
from app.search import words
from tests.test_search import add, axis, client, ids  # noqa: F401  (the client fixture)


def printed(photo: int, text: str) -> None:
    with connect() as db:
        db.execute("INSERT INTO ocr (rowid, text) VALUES (?, ?)", (photo, text))


@pytest.fixture()
def signs(client):  # noqa: F811
    printed(20, "AVENUE\nDE TOURVILLE")
    printed(21, "Population of Qatar, 2014")
    printed(22, "Cat food")
    return client


def search(client, text):  # noqa: F811
    response = client.post("/api/search", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()["results"]


def test_quoted_words_must_be_printed_together(signs):
    assert [r["id"] for r in search(signs, '"avenue de tourville"')] == [20]
    assert search(signs, '"tourville avenue"') == []
    assert search(signs, "“de Tourville”")[0]["text"] == "AVENUE DE TOURVILLE"


def test_printed_words_join_what_pictures_show(signs):
    got = search(signs, "cat")
    assert [r["id"] for r in got][:3] == [1, 2, 3]  # real cats come before the word "cat"
    assert got[-1]["id"] == 22 and got[-1]["text"] == "Cat food"


def test_hidden_pictures_and_odd_input(signs):
    with connect() as db:
        db.execute("UPDATE photos SET missing=1 WHERE id=20")
    assert words.find("", ["tourville"]) == {}
    for text in ('"', '""', "' OR 1=1 --", 'NEAR("a" "b")', "*", "a AND"):
        words.find(*words.split_quotes(text))


def test_one_word_of_many_is_not_enough(signs):
    assert set(words.find("a chart about qatar")) == {21}
    assert words.find("a chart about qatar")[21].coverage == 0.5
    assert words.find("population qatar")[21].coverage == 1
