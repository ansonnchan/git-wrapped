from app.db import carry_on, database
from app.limits import visitor


def count_visit(recap: str) -> None:
    """Count different recaps and visitors. Redis keeps an estimate, not who they were."""
    # to see the totals, run PFCOUNT all-recaps or PFCOUNT all-visitors on the database
    with carry_on():
        database().pfadd("all-recaps", recap)
        database().pfadd("all-visitors", visitor.get())
