import pytest

from specductor.domain.errors import InvalidProjectSlugError
from specductor.domain.project import ProjectSlug


@pytest.mark.parametrize("value", ["acme", "acme-portal", "a1-b2", "x", "a" * 63])
def test_accepts_valid_slugs(value: str) -> None:
    assert ProjectSlug(value).value == value


@pytest.mark.parametrize(
    "value",
    [
        "",
        "Acme",
        "acme_portal",
        "-acme",
        "acme-",
        "acme--portal",
        "acme portal",
        "a" * 64,
    ],
)
def test_rejects_invalid_slugs(value: str) -> None:
    with pytest.raises(InvalidProjectSlugError):
        ProjectSlug(value)
