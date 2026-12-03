

from questions.models import Question, QuestionTopic
from social.models import GroupMembership, Notification
from social.services import friend_ids

from .models import UserBadge, UserQuestionProgress


BADGES = [
    # Solving
    {"code": "FIRST_SOLVE", "name": "First Blood", "icon": "Sword",
     "description": "Fully solve your first question."},
    {"code": "SOLVED_5", "name": "Getting Serious", "icon": "Arrow",
     "description": "Solve 5 questions."},
    {"code": "SOLVED_10", "name": "Grinder", "icon": "Gem",
     "description": "Solve 10 questions."},
    {"code": "SOLVED_25", "name": "Completionist", "icon": "QuestCompass",
     "description": "Solve 25 questions."},
    {"code": "FIRST_MEDIUM", "name": "Level Headed", "icon": "Bow",
     "description": "Solve a medium question."},
    {"code": "FIRST_HARD", "name": "Giant Slayer", "icon": "Axe",
     "description": "Solve a hard question."},
    {"code": "PERFECT_FIRST_TRY", "name": "Flawless", "icon": "Star",
     "description": "Pass every test on your first attempt."},
    {"code": "SPEED_RECORD", "name": "Speedrunner", "icon": "Boots",
     "description": "Beat your own best runtime on a question."},
    {"code": "TOPIC_MASTER", "name": "Topic Master", "icon": "Ring",
     "description": "Solve every question in a topic."},
    # Consistency
    {"code": "STREAK_3", "name": "Warming Up", "icon": "Fire",
     "description": "Reach a 3-day streak."},
    {"code": "STREAK_7", "name": "On Fire", "icon": "Lightning",
     "description": "Reach a 7-day streak."},
    {"code": "STREAK_14", "name": "Unstoppable", "icon": "MagicWand",
     "description": "Reach a 14-day streak."},
    {"code": "COMEBACK", "name": "Comeback Kid", "icon": "Shield",
     "description": "Let a streak freeze save your streak."},
    {"code": "DAILY_DONE", "name": "Daily Grinder", "icon": "Key",
     "description": "Complete a daily challenge."},
    # Levels
    {"code": "LEVEL_5", "name": "Mid-level", "icon": "LevelUp",
     "description": "Reach level 5."},
    {"code": "LEVEL_10", "name": "Staff Engineer", "icon": "Crown",
     "description": "Reach level 10."},
    # Social
    {"code": "SOCIAL_BUTTERFLY", "name": "Social Butterfly", "icon": "Heart",
     "description": "Have 3 friends."},
    {"code": "SQUAD_UP", "name": "Squad Up", "icon": "Flag",
     "description": "Create or join a study group."},
    {"code": "GOAL_SETTER", "name": "Goal Setter", "icon": "Edit",
     "description": "Set a shared goal for your group."},
    {"code": "GOAL_FINISHER", "name": "Team Player", "icon": "Trophy",
     "description": "Complete a shared goal with your group."},
    # Account
    {"code": "LOCKED_IN", "name": "Locked In", "icon": "Lock",
     "description": "Turn on two-step login."},
]

BADGES_BY_CODE = {badge["code"]: badge for badge in BADGES}


def grant(user, code):
    """Unlock one badge (no-op if already earned) and notify the user.
    Returns {"code", "name"} when newly earned, else None."""
    _, created = UserBadge.objects.get_or_create(user=user, code=code)
    if not created:
        return None

    badge = BADGES_BY_CODE[code]
    Notification.objects.create(
        recipient=user,
        notification_type=Notification.NotificationType.BADGE_EARNED,
        title="Badge Unlocked!",
        message=f"{badge['name']}: {badge['description']}",
    )
    return {"code": code, "name": badge["name"], "icon": badge["icon"]}


def award_badges(user, user_progress, level, events=()):
    """Check every progress-based badge after a submission. `events` are
    one-off facts about this submission that can't be recomputed later
    ("PERFECT_FIRST_TRY", "DAILY_DONE", "SPEED_RECORD")."""
    solved = UserQuestionProgress.objects.filter(
        user=user, first_solved_at__isnull=False
    )

    solved_count = solved.count()
    earned_rules = {
        "FIRST_SOLVE": solved_count >= 1,
        "SOLVED_5": solved_count >= 5,
        "SOLVED_10": solved_count >= 10,
        "SOLVED_25": solved_count >= 25,
        "FIRST_MEDIUM": solved.filter(
            question__difficulty=Question.Difficulty.MEDIUM
        ).exists(),
        "FIRST_HARD": solved.filter(
            question__difficulty=Question.Difficulty.HARD
        ).exists(),
        "TOPIC_MASTER": _mastered_a_topic(solved),
        "STREAK_3": user_progress.longest_streak >= 3,
        "STREAK_7": user_progress.longest_streak >= 7,
        "STREAK_14": user_progress.longest_streak >= 14,
        "LEVEL_5": level >= 5,
        "LEVEL_10": level >= 10,
        # Social state is also re-checked here so badges earned before
        # these rules existed still unlock on the next submission.
        "SOCIAL_BUTTERFLY": len(friend_ids(user)) >= 3,
        "SQUAD_UP": GroupMembership.objects.filter(
            user=user, status=GroupMembership.Status.ACTIVE
        ).exists(),
    }
    for event in events:
        earned_rules[event] = True

    already = set(user.badges.values_list("code", flat=True))
    new = [
        grant(user, code)
        for code, earned in earned_rules.items()
        if earned and code not in already
    ]
    return [badge for badge in new if badge]


def _mastered_a_topic(solved):
    """True if every published question in at least one topic is solved."""
    solved_ids = set(solved.values_list("question_id", flat=True))
    by_topic = {}
    for topic_id, question_id in QuestionTopic.objects.filter(
        question__is_published=True
    ).values_list("topic_id", "question_id"):
        by_topic.setdefault(topic_id, set()).add(question_id)
    return any(ids <= solved_ids for ids in by_topic.values())


def badge_list(user):
    """Every badge, earned or not, for the profile grid."""
    earned = dict(user.badges.values_list("code", "earned_at"))
    return [
        {**badge, "earned_at": earned.get(badge["code"])}
        for badge in BADGES
    ]
