from django.db.models import Q, Sum

from questions.models import Company, CompanyTopicScore, Question


def get_recommended_questions(company_name, limit=10):
    company = Company.objects.get(
        name=company_name,
    )

    questions = (
        Question.objects
        .filter(is_published=True)
        .filter(
            question_topics__topic__company_scores__company=company,
        )
        .annotate(
            recommendation_score=Sum(
                "question_topics__topic__company_scores__score",
                filter=Q(
                    question_topics__topic__company_scores__company=company,
                ),
            )
        )
        .order_by(
            "-recommendation_score",
            "title",
        )
    )

    return questions[:limit]


def get_top_companies_for_question(question, limit=3):
    topic_ids = question.question_topics.values_list("topic_id", flat=True)

    scores = (
        CompanyTopicScore.objects
        .filter(topic_id__in=topic_ids)
        .values("company__name")
        .annotate(total_score=Sum("score"))
        .order_by("-total_score")[:limit]
    )

    return [row["company__name"] for row in scores]