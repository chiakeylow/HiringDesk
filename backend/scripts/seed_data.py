"""Made-up sample data: one Junior Data Analyst job and six candidates.

Each question lists its correct answer first; options are shuffled when seeded.
Candidate answers are chosen so the scores match the Shortlist design.
"""

from dataclasses import dataclass, field
from enum import Enum


@dataclass(frozen=True)
class SeedQuestion:
    sub_skill: str
    text: str
    correct: str
    wrong: tuple[str, str, str]


@dataclass(frozen=True)
class SeedJob:
    title: str
    summary: str
    duties: list[str]
    needs: list[str]
    level: str
    salary_min: int
    salary_max: int
    start_within_days: int
    work_permit_required: bool
    pass_mark: int


@dataclass(frozen=True)
class SeedSkill:
    name: str
    description: str
    weight: int
    questions: tuple[SeedQuestion, ...]


class Miss(Enum):
    WRONG = "wrong option"
    NOT_SURE = "I am not sure"
    UNANSWERED = "no answer"


@dataclass(frozen=True)
class SeedCandidate:
    name: str
    salary_wanted: int
    start_in_days: int
    test_minutes: int
    # Question number in test order (0-14) -> how it was missed. Others are correct.
    misses: dict[int, Miss] = field(default_factory=dict)
    needs_work_permit: bool = False


JOB = SeedJob(
    title="Junior Data Analyst",
    summary=(
        "Help our retail team understand what sells, where, and why. You will turn store "
        "data into clear answers that managers can act on."
    ),
    duties=[
        "Write SQL to answer questions from store managers",
        "Build and check the weekly sales report",
        "Use Python to clean and combine data",
    ],
    needs=[
        "Good SQL, including joins",
        "Basic Python",
        "Able to work well with people outside the data team",
    ],
    level="junior",
    salary_min=3800,
    salary_max=4600,
    start_within_days=30,
    work_permit_required=True,
    pass_mark=60,
)

Q = SeedQuestion

SKILLS = (
    SeedSkill(
        "SQL",
        "Basic queries, joins, query speed",
        40,
        (
            Q(
                "Basic queries",
                "Which query returns only the stores in the North region?",
                "SELECT * FROM stores WHERE region = 'North'",
                (
                    "SELECT * FROM stores ORDER BY region = 'North'",
                    "SELECT region FROM stores GROUP BY region",
                    "SELECT * FROM stores LIMIT 'North'",
                ),
            ),
            Q(
                "Basic queries",
                "You need total sales per store. What do you add to SELECT store_id, SUM(amount)?",
                "GROUP BY store_id",
                ("ORDER BY store_id", "WHERE store_id IS NOT NULL", "DISTINCT store_id"),
            ),
            Q(
                "Joins",
                "You want customers who have no orders. How do you join customers to orders?",
                "LEFT JOIN, then keep rows where the order is empty",
                (
                    "INNER JOIN, then sort by order date",
                    "INNER JOIN, then count the orders",
                    "RIGHT JOIN, then keep rows where the customer is empty",
                ),
            ),
            Q(
                "Joins",
                "An INNER JOIN of sales to products returns fewer rows than sales has. Why?",
                "Some sales have a product ID that is not in products",
                (
                    "INNER JOIN always removes duplicate rows",
                    "The products table has more columns than sales",
                    "INNER JOIN only returns the first 1,000 rows",
                ),
            ),
            Q(
                "Query speed",
                "A query that filters 50 million sales rows by sale_date is slow. What helps most?",
                "Add an index on sale_date",
                (
                    "Use SELECT * instead of listing columns",
                    "Add ORDER BY sale_date",
                    "Wrap sale_date in a function inside WHERE",
                ),
            ),
            Q(
                "Query speed",
                "Which command shows how the database plans to run your query?",
                "EXPLAIN",
                ("DESCRIBE", "SHOW TABLES", "COMMIT"),
            ),
        ),
    ),
    SeedSkill(
        "Python",
        "Syntax, debugging, problem solving",
        40,
        (
            Q(
                "Syntax",
                "What does len([3, 1, 4][1:]) return?",
                "2",
                ("3", "1", "An error"),
            ),
            Q(
                "Syntax",
                "Which line builds a list of the squares of 1, 2 and 3?",
                "[n * n for n in range(1, 4)]",
                (
                    "[n * n for n in range(1, 3)]",
                    "[n * n for n in 1..3]",
                    "list(n * n, range(3))",
                ),
            ),
            Q(
                "Debugging",
                "In a loop, total = total + price fails with NameError: 'total' is not defined. "
                "What is the fix?",
                "Set total = 0 before the loop",
                (
                    "Rename price to total",
                    "Wrap the line in try and ignore the error",
                    "Import total at the top of the file",
                ),
            ),
            Q(
                "Debugging",
                "pandas.read_csv fails with UnicodeDecodeError. What do you try first?",
                "Pass the file's encoding, for example encoding='latin-1'",
                (
                    "Rename the file to .txt",
                    "Pass sep=';'",
                    "Use read_excel instead",
                ),
            ),
            Q(
                "Problem solving",
                "sales is a dict of product to units sold. Which gives the 3 best sellers?",
                "sorted(sales, key=sales.get, reverse=True)[:3]",
                ("sorted(sales)[:3]", "max(sales)[:3]", "list(sales)[-3:]"),
            ),
            Q(
                "Problem solving",
                "this_week and last_week are lists of store IDs. Which finds stores "
                "that appear only this week?",
                "set(this_week) - set(last_week)",
                (
                    "this_week - last_week",
                    "set(this_week) & set(last_week)",
                    "this_week + last_week",
                ),
            ),
        ),
    ),
    SeedSkill(
        "Working with others",
        "Communication, disagreement, asking for help",
        20,
        (
            Q(
                "Communication",
                "A store manager says the numbers in your report look wrong. What do you do first?",
                "Ask which numbers look wrong and what they expected to see",
                (
                    "Send them the SQL so they can check it",
                    "Explain that the data comes straight from the system",
                    "Rebuild the report from scratch",
                ),
            ),
            Q(
                "Disagreement",
                "A teammate wants to leave returns out of the sales report. You think that "
                "hides real losses. What do you do?",
                "Show both versions with numbers and agree together which fits the question",
                (
                    "Keep returns in without telling them",
                    "Do it their way to avoid an argument",
                    "Ask your manager to decide before you talk to them",
                ),
            ),
            Q(
                "Asking for help",
                "You have been stuck for half a day on a data source you do not understand. "
                "What do you do?",
                "Ask someone who knows the source, and say what you already tried",
                (
                    "Keep trying alone until it works",
                    "Leave that data out without telling anyone",
                    "Guess what the columns mean",
                ),
            ),
        ),
    ),
)

W, NS, NA = Miss.WRONG, Miss.NOT_SURE, Miss.UNANSWERED

# Questions 0-5 are SQL, 6-11 Python, 12-14 Working with others.
CANDIDATES = (
    SeedCandidate("Priya Nair", 4400, 21, 11, {11: W}),  # 100, 83, 100 -> 93%
    SeedCandidate("Daniel Koh", 4900, 14, 13, {5: NS, 9: W, 13: W}),  # 83, 83, 67 -> 80%
    SeedCandidate("Mei Tan", 4200, 30, 16, {4: W, 5: W, 8: NS, 14: W}),  # 67, 83, 67 -> 73%
    SeedCandidate("Arif Rahman", 4300, 60, 14, {3: W, 8: W, 9: NS, 10: NA, 12: W}),  # -> 67%
    SeedCandidate("Jonas Lim", 3900, 0, 18, {2: W, 4: NS, 5: W, 7: W, 8: W, 9: NS, 11: NA}),
    SeedCandidate(
        "Hana Wong", 4000, 30, 15, {1: W, 3: NS, 4: W, 5: NA, 8: W, 10: W, 11: NS, 13: W, 14: W}
    ),
)

# A candidate who has not started yet, so the candidate screens can be tried at once.
# The token is fixed and public on purpose: it only opens this made-up demo candidate.
DEMO_INVITE_NAME = "Alex Tan"
DEMO_INVITE_TOKEN = "demo-invite-alex-tan"
