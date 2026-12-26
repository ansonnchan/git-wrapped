import pytest

from app.comparisons import COMPARISONS, describe, get_comparisons


@pytest.mark.parametrize(
    ("ratio", "text"),
    [
        (0.001, "read 1% of Emma"),
        (0.994, "read 99% of Emma"),
        (0.996, "read Emma once"),
        (1.04, "read Emma once"),
        (1.25, "read Emma 1.2 times"),
        (2.0, "read Emma twice"),
        (9.96, "read Emma 10 times"),
        (19.6, "read Emma 20 times"),
    ],
)
def test_describe(ratio: float, text: str) -> None:
    assert describe("read", "Emma", ratio) == text


def test_every_active_account_gets_a_comparison() -> None:
    assert get_comparisons(0) == []
    assert all(get_comparisons(n) for n in [*range(1, 20_000), 1_000_000, 10_000_000])


def test_comparisons_suit_the_number() -> None:
    small = {item["note"] for item in get_comparisons(9)}
    large = {item["note"] for item in get_comparisons(1982)}
    assert "8 slices" in small and "720 pages" not in small
    assert "720 pages" in large and "8 slices" not in large


def test_same_order_on_refresh() -> None:
    assert get_comparisons(1982) == get_comparisons(1982)


def test_sizes_are_in_order() -> None:
    # the fallback for tiny and huge numbers uses the first and last items
    sizes = [item[3] for item in COMPARISONS]
    assert sizes == sorted(sizes)
