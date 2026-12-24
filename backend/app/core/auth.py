"""Who is acting. The one place real login will plug into.

Phase 2 has no login yet, so every HR request acts as the demo HR user.
Phase 3 replaces this with the seeded HR user's session.
"""

DEMO_HR_ACTOR = "hr:demo"


def current_hr_actor() -> str:
    return DEMO_HR_ACTOR
