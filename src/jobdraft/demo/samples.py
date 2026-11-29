"""Invented sample data. Domains ending in `.example` can never be real."""

FACTS = [
    "I rebuilt a nightly batch data pipeline in Python and Spark, cutting its run time from six hours to 50 minutes.",
    "I moved 40 reporting tables to dbt with tests, so broken data is caught before analysts see it.",
    "I set up Airflow for a team of five and wrote the on-call guide the team still uses.",
    "I designed an event pipeline on Kafka that handles about 20 million events a day.",
    "I mentor two junior engineers and run our weekly design review.",
    "I reduced our cloud warehouse bill by 30% by reshaping the largest queries and tables.",
]

PROFILE = {
    "name": "Sam Rivera",
    "headline": "Data engineer, 8 years, Python, SQL and streaming",
    "years_experience": 8,
    "current_title": "Senior Data Engineer",
    "skills": ["Python", "SQL", "Spark", "dbt", "Airflow", "Kafka", "AWS", "Snowflake"],
    "domains": ["retail", "logistics"],
    "highlights": FACTS[:4],
    "education": ["BSc Computer Science"],
    "locations": ["Berlin"],
    "seniority": "senior",
}

RESUME = "\n".join(
    [
        "SAM RIVERA (invented sample person)",
        "Senior Data Engineer, Berlin. 8 years of experience.",
        "Skills: Python, SQL, Spark, dbt, Airflow, Kafka, AWS, Snowflake.",
        "Experience",
        *(f"- {fact}" for fact in FACTS),
        "Education: BSc Computer Science.",
    ]
)


def _dim(score, evidence, matched=(), missing=()):
    return {"score": score, "evidence": evidence, "matched": list(matched), "missing": list(missing)}


JOBS = [
    {
        "seen_on": "a job board",
        "posting": (
            "Senior Data Engineer at Northwind Analytics, Berlin (hybrid).\n"
            "We need someone to own our batch and streaming data pipelines. Required: Python, SQL, "
            "Spark and Kafka, 6+ years of experience. Nice to have: dbt and Terraform.\n"
            "Contact Priya Nair at priya.nair@northwind.example."
        ),
        "extract": {
            "title": "Senior Data Engineer", "company": "Northwind Analytics", "location": "Berlin",
            "work_mode": "hybrid", "experience_min": 6,
            "must_have_skills": ["Python", "SQL", "Spark", "Kafka"],
            "nice_to_have_skills": ["dbt", "Terraform"], "seniority": "senior",
            "contact_email": "priya.nair@northwind.example", "contact_name": "Priya Nair",
            "summary": "Own batch and streaming data pipelines.", "confidence": 0.9,
        },
        "score": {
            "role_alignment": _dim(95, "The same role as the target."),
            "must_have_skills": _dim(94, "All four required skills are in the resume.",
                                     ["Python", "SQL", "Spark", "Kafka"]),
            "nice_to_have_skills": _dim(60, "dbt is shown, Terraform is not.", ["dbt"], ["Terraform"]),
            "experience_fit": _dim(100, "8 years against 6 required."),
            "location_fit": _dim(90, "Based in Berlin."),
            "seniority_fit": _dim(95, "Senior to senior."),
            "red_flags": [], "one_line_verdict": "A strong match for the pipelines the posting describes.",
        },
        "letter": {
            "subject": "Senior Data Engineer - Northwind Analytics",
            "opening": "It asks for ownership of batch and streaming data pipelines.",
            "fits": [
                {"fact": 1, "fit": 3, "asks": "batch data pipelines"},
                {"fact": 4, "fit": 3, "asks": "streaming data pipelines"},
                {"fact": 2, "fit": 2, "asks": "dbt"},
                {"fact": 3, "fit": 1, "asks": ""},
                {"fact": 5, "fit": 0, "asks": ""},
            ],
        },
    },
    {
        "seen_on": "a newsletter",
        "posting": (
            "Analytics Engineer, Fabrikam Health. Remote.\n"
            "Build tested data models in dbt and Snowflake and work closely with analysts. "
            "Required: SQL, dbt. Experience with healthcare data is a plus."
        ),
        "extract": {
            "title": "Analytics Engineer", "company": "Fabrikam Health", "location": "Remote",
            "work_mode": "remote", "must_have_skills": ["SQL", "dbt"],
            "nice_to_have_skills": ["healthcare data"], "summary": "Build tested data models.",
            "confidence": 0.8,
        },
        "score": {
            "role_alignment": _dim(75, "An adjacent role the target prepares for."),
            "must_have_skills": _dim(92, "SQL and dbt are shown.", ["SQL", "dbt"]),
            "nice_to_have_skills": _dim(10, "No healthcare work.", [], ["healthcare data"]),
            "experience_fit": _dim(None, "Not stated."),
            "location_fit": _dim(100, "Remote."),
            "seniority_fit": _dim(None, "The title carries no level."),
            "red_flags": [], "one_line_verdict": "Good skills match in a new industry.",
        },
        "letter": {
            "subject": "Analytics Engineer - Fabrikam Health",
            "opening": "It asks for tested data models in dbt and Snowflake.",
            "fits": [{"fact": 2, "fit": 3, "asks": "tested data models in dbt"},
                     {"fact": 5, "fit": 1, "asks": ""}],
        },
    },
    {
        "seen_on": "a recruiter's message",
        "posting": (
            "Engineering Manager, Contoso Logistics, London, onsite five days.\n"
            "Lead three teams of twelve engineers in total. Required: 5 years of people "
            "management, hiring and budgeting. Java background preferred."
        ),
        "extract": {
            "title": "Engineering Manager", "company": "Contoso Logistics", "location": "London",
            "work_mode": "onsite", "experience_min": 5,
            "must_have_skills": ["people management", "hiring", "budgeting"],
            "nice_to_have_skills": ["Java"], "seniority": "manager",
            "summary": "Lead three engineering teams.", "confidence": 0.8,
        },
        "score": {
            "role_alignment": _dim(35, "A management role; the target is hands-on engineering."),
            "must_have_skills": _dim(25, "Mentoring is shown; hiring and budgeting are not.", [],
                                     ["people management", "hiring", "budgeting"]),
            "nice_to_have_skills": _dim(0, "No Java.", [], ["Java"]),
            "experience_fit": _dim(30, "No years of people management shown."),
            "location_fit": _dim(25, "London is not listed."),
            "seniority_fit": _dim(45, "One level above the current role."),
            "red_flags": ["Onsite five days in London"],
            "one_line_verdict": "A different function from the one you are looking for.",
        },
        "letter": {
            "subject": "Engineering Manager - Contoso Logistics",
            "opening": "It asks for people management across three teams.",
            "fits": [{"fact": 5, "fit": 2, "asks": "people management"},
                     {"fact": 3, "fit": 2, "asks": "lead teams"}],
        },
    },
]
