import random

# one contribution = one unit: (unit, verb, thing, size, how the size is explained)
COMPARISONS = [
    ("a guitar string", "strung", "a guitar", 6, "6 strings"),
    ("a pizza slice", "eaten", "a whole pizza", 8, "8 slices"),
    ("a life", "used up", "a cat's nine lives", 9, "9 lives"),
    ("a line of poetry", "recited", "the Zen of Python", 19, "19 lines"),
    ("a playing card", "dealt", "a full deck", 52, "52 cards"),
    ("a piano key", "built", "a piano keyboard", 88, "88 keys"),
    ("a byte", "filled", "an Atari 2600's memory", 128, "128 bytes"),
    ("a page", "read", "The Great Gatsby", 180, "180 pages"),
    ("an episode", "watched", "The Office (US)", 201, "201 episodes"),
    ("a second of music", "played", "Bohemian Rhapsody", 355, "5:55 long"),
    ("a second of music", "played", "the 10-minute All Too Well", 613, "10:13 long"),
    ("a page", "read", "Moby-Dick", 720, "720 pages"),
    ("a stair", "climbed", "the Empire State Building", 1_576, "1,576 steps to the 86th floor"),
    ("a word of memory", "filled", "the Apollo 11 guidance computer's RAM", 2_048, "2,048 words"),
    ("a stair", "climbed", "Vancouver's Grouse Grind", 2_830, "2,830 stairs"),
    ("a LEGO brick", "built", "the big Millennium Falcon", 7_541, "7,541 pieces"),
    ("a metre", "climbed", "Everest", 8_849, "8,849 metres above sea level"),
    ("a scroll", "read", "the Library of Alexandria", 40_000, "40,000 scrolls, the lowest modern estimate"),
]


def describe(verb: str, thing: str, ratio: float) -> str:
    if ratio < 0.995:
        return f"{verb} {max(1, round(ratio * 100))}% of {thing}"
    times = round(ratio, 1) if ratio < 10 else round(ratio)
    return f"{verb} {thing} " + {1: "once", 2: "twice"}.get(times, f"{times:g} times")


def get_comparisons(contributions: int) -> list[dict[str, str]]:
    """Comparisons that suit the number, from a quarter of the way to 20 times over."""
    if contributions == 0:
        return []
    fitting = [item for item in COMPARISONS if 0.25 <= contributions / item[3] <= 20]
    # very small and very large numbers fall outside every range
    fitting = fitting or [COMPARISONS[0] if contributions < COMPARISONS[0][3] else COMPARISONS[-1]]

    # seeded, so refreshing keeps the same order
    random.Random(contributions).shuffle(fitting)
    return [
        {
            "text": f"If every contribution were {unit}, you'd have {describe(verb, thing, contributions / size)}.",
            "note": note,
        }
        for unit, verb, thing, size, note in fitting
    ]
