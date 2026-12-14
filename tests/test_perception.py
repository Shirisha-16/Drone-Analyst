from analyst.perception import parse_caption


def test_parses_blue_f150() -> None:
    dets = parse_caption("Frame 2: a blue Ford F150 entered the main gate")
    assert any(d.make == "Ford" and d.model == "F150" and d.color == "blue" for d in dets)


def test_parses_loitering_person() -> None:
    dets = parse_caption("the same person in a dark hoodie is still loitering near the main gate")
    person = next(d for d in dets if d.object_type == "person")
    assert person.action == "loitering"


def test_person_has_left_is_not_a_detection() -> None:
    dets = parse_caption("person has left. An unattended black backpack sits against the post")
    assert not any(d.object_type == "person" for d in dets)
    assert any(d.object_type == "bag" for d in dets)


def test_parses_unattended_bag() -> None:
    dets = parse_caption("An unattended black backpack sits against the main gate post")
    bag = next(d for d in dets if d.object_type == "bag")
    assert bag.action == "unattended"
    assert bag.color == "black"
