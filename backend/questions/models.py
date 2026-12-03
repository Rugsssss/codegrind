from django.db import models
from django.conf import settings


class Company(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
    )

    # Many-to-many through the weighted CompanyTopicScore join table.
    topics = models.ManyToManyField(
        "Topic",
        through="CompanyTopicScore",
        related_name="companies",
    )

    def __str__(self):
        return self.name


class Topic(models.Model):
    name = models.CharField(
        max_length=100,
        unique=True,
    )

    def __str__(self):
        return self.name


class CompanyTopicScore(models.Model):
    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="topic_scores",
    )

    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="company_scores",
    )

    score = models.DecimalField(
        max_digits=4,
        decimal_places=2,
    )

    source_name = models.CharField(
        max_length=200,
        blank=True,
    )

    source_url = models.URLField(
        blank=True,
    )

    source_window = models.CharField(
        max_length=50,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "topic"],
                name="unique_company_topic",
            )
        ]

    def __str__(self):
        return f"{self.company} - {self.topic}: {self.score}"


class Question(models.Model):
    class Difficulty(models.TextChoices):
        EASY = "EASY", "Easy"
        MEDIUM = "MEDIUM", "Medium"
        HARD = "HARD", "Hard"

    title = models.CharField(
        max_length=200,
        unique=True,
    )

    description = models.TextField()

    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
    )
    source_slug = models.CharField(
    max_length=100,
    )

    source_name = models.CharField(
        max_length=100,
    )

    source_url = models.URLField(blank=True)

    is_published = models.BooleanField(default=True)

    source_license = models.CharField(
        max_length=100,
        blank=True,
    )

    # Many-to-many through the QuestionTopic join table.
    topics = models.ManyToManyField(
        Topic,
        through="QuestionTopic",
        related_name="questions",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source_name", "source_slug"],
                name="unique_question_source",
            )
        ]

    def __str__(self):
        return self.title


class QuestionTopic(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="question_topics",
    )

    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="question_topics",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["question", "topic"],
                name="unique_question_topic",
            )
        ]

    def __str__(self):
        return f"{self.question} - {self.topic}"


class TestCase(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="test_cases",
    )

    source_uuid = models.UUIDField(
        unique=True,
    )

    description = models.TextField(
        blank=True,
    )

    property_name = models.CharField(
        max_length=100,
    )

    input_data = models.JSONField()

    expected_output = models.JSONField(
        null=True,
        blank=True,
    )

    order = models.PositiveIntegerField(
        default=0,
    )

    is_hidden = models.BooleanField(
        default=False,
    )

    def __str__(self):
        return f"{self.question} - Test {self.order}"

class Submission(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PASSED = "PASSED", "Passed"
        FAILED = "FAILED", "Failed"
        ERROR = "ERROR", "Error"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submissions",
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="submissions",
    )

    language = models.CharField(
        max_length=50,
    )

    source_code = models.TextField()

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )

    # What this submission earned beyond question XP: bonuses (daily
    # challenge, group boost), a personal-best runtime, new badges, a used
    # streak freeze. Filled in by progress.services.record_submission_progress.
    rewards = models.JSONField(
        default=dict,
        blank=True,
    )

    passed_tests = models.PositiveIntegerField(
        default=0,
    )

    total_tests = models.PositiveIntegerField(
        default=0,
    )

    xp_earned = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return (
            f"{self.user} - "
            f"{self.question} - "
            f"{self.status}"
        )
    
class SubmissionTestResult(models.Model):
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="test_results",
    )

    test_case = models.ForeignKey(
        TestCase,
        on_delete=models.CASCADE,
        related_name="submission_results",
    )

    passed = models.BooleanField(
        default=False,
    )

    actual_output = models.JSONField(
        null=True,
        blank=True,
    )

    error_message = models.TextField(
        blank=True,
    )

    execution_time_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    def __str__(self):
        result = "Passed" if self.passed else "Failed"

        return (
            f"{self.submission} - "
            f"Test {self.test_case.order} - "
            f"{result}"
        )

class TopicResourceCache(models.Model):
    """GitHub search results stored per query, so the external API is called
    at most once a day per topic and the last good results can be served
    while GitHub is unreachable (see questions/resources.py)."""

    query = models.CharField(
        max_length=200,
        unique=True,
    )

    resources = models.JSONField(
        default=list,
    )

    # When resources were last fetched successfully (null = never).
    fetched_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Last failed attempt, so a GitHub outage isn't retried on every view.
    failed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    def __str__(self):
        return self.query
