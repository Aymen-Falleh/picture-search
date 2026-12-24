import pytest

from app.search.parser import parse

NAMES = {
    "aymen": [1], "me": [1], "sam": [2], "sam lee": [3], "miso": [4], "my cat": [4, 5], "rose": [6],
}  # fmt: skip


@pytest.mark.parametrize(
    ("sentence", "text", "subjects", "mode"),
    [
        ("a cat on a sofa", "a cat on a sofa", [], "together"),
        ("me", "", [1], "together"),
        ("show me Sam", "", [2], "together"),
        ("show me a beach", "show me a beach", [], "together"),
        ("pictures of me with Sam", "", [1, 2], "together"),
        ("me and Sam at the beach", "at the beach", [1, 2], "together"),
        ("Sam or Miso", "", [2, 4], "any"),
        ("either Sam or me in the snow", "in the snow", [2, 1], "any"),
        ("only Sam", "", [2], "only"),
        ("just me and Sam at night", "at night", [1, 2], "only"),
        ("me alone in the forest", "in the forest", [1], "only"),
        ("Sam Lee's birthday cake", "birthday cake", [3], "together"),
        ("my cat on the sofa", "on the sofa", [4, 5], "any"),
        ("Miso sleeping", "sleeping", [4], "together"),
        ("a sunset with Sam", "sunset", [2], "together"),
        ("some samples", "some samples", [], "together"),
        ("Only Sam", "", [2], "only"),
        ("me and my cat", "", [1, 4, 5], "together"),
        ('"Sam\'s Pizza"', '"Sam\'s Pizza"', [], "together"),
        ('menu "call me maybe" with Sam', 'menu "call me maybe"', [2], "together"),
    ],
)
def test_names_are_separated_from_the_description(sentence, text, subjects, mode):
    got = parse(sentence, NAMES)
    assert (got.text, got.subjects, got.mode) == (text, subjects, mode)
