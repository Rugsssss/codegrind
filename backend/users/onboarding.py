EXPERIENCE_LEVELS = [
    {
        "value": "STUDENT",
        "label": "Student",
    },
    {
        "value": "ENTRY",
        "label": "Entry Level",
    },
    {
        "value": "MID",
        "label": "Mid Level",
    },
    {
        "value": "SENIOR",
        "label": "Senior",
    },
]


PREFERRED_LANGUAGES = [
    {
        "value": "python",
        "label": "Python",
    },
    {
        "value": "java",
        "label": "Java",
    },
    {
        "value": "javascript",
        "label": "JavaScript",
    },
    {
        "value": "cpp",
        "label": "C++",
    },
]


VALID_EXPERIENCE_LEVELS = {
    option["value"]
    for option in EXPERIENCE_LEVELS
}


VALID_PREFERRED_LANGUAGES = {
    option["value"]
    for option in PREFERRED_LANGUAGES
}