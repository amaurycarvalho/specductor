from specductor.domain.ids import new_uuid7


def test_generates_uuid_version_seven() -> None:
    assert new_uuid7().version == 7


def test_generated_identifiers_are_unique() -> None:
    values = {new_uuid7() for _ in range(200)}
    assert len(values) == 200
