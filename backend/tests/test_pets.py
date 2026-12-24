import numpy as np

from app.indexing.pets import PetFinder

PICTURE = np.zeros((600, 1000, 3), np.uint8)


class Finder(PetFinder):
    """The real decisions with made-up looks: whole picture first, then its parts."""

    def __init__(self, whole, part, hint):
        self.sure, self.sure_closer, self.hint = 0.25, 0.5, 0.05
        self.whole, self.part, self.animal, self.looks = whole, part, hint, []

    def _look(self, rgb):
        self.looks.append(rgb.shape[:2])
        scores = self.whole if len(self.looks) == 1 else self.part
        boxes = np.array([[100.0, 100.0, 200.0, 100.0]] * len(scores)).reshape(-1, 4)
        return boxes, np.array(scores).reshape(-1, 2), self.animal


def test_a_clear_pet_needs_one_look():
    finder = Finder(whole=[[0.1, 0.8]], part=[], hint=0.8)
    (pet,) = finder(PICTURE)
    assert pet.kind == "dog" and len(finder.looks) == 1
    assert np.allclose(pet.box, (0.1, 100 / 600, 0.2, 100 / 600))


def test_no_trace_of_an_animal_ends_the_search():
    finder = Finder(whole=[], part=[[0.9, 0.1]], hint=0.01)
    assert finder(PICTURE) == [] and len(finder.looks) == 1


def test_a_faint_trace_gets_a_closer_look():
    finder = Finder(whole=[], part=[[0.9, 0.1]], hint=0.1)
    pets = finder(PICTURE)
    assert finder.looks[1:] == [(600, 600), (600, 600)]
    assert sorted(round(p.box[0], 2) for p in pets) == [0.1, 0.5]  # moved to its part


def test_a_closer_look_must_be_surer():
    assert Finder(whole=[], part=[[0.4, 0.1]], hint=0.1)(PICTURE) == []


def test_one_animal_is_not_both_a_cat_and_a_dog():
    assert len(Finder(whole=[[0.5, 0.6], [0.7, 0.3]], part=[], hint=0.7)(PICTURE)) == 1
