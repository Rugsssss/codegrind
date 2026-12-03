

import logging
import os
import re
from datetime import timedelta

import requests
from django.utils import timezone

from questions.models import TopicResourceCache


logger = logging.getLogger(__name__)

GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")  # optional: raises the rate limit

RESULTS_PER_TOPIC = 4
FRESH_FOR = timedelta(hours=24)
# Don't hit GitHub on every page view while it's down or rate-limiting us.
RETRY_AFTER_FAILURE = timedelta(minutes=5)
TIMEOUT_SECONDS = 5

# CodeGrind topic -> GitHub topic tag. Free-text searches like "Stacks Queues
# algorithms" match junk (config dumps, unrelated libraries); owner-curated
# topic tags combined with topic:algorithms return actual learning repos.
TOPIC_TAGS = {
    "Arrays": "arrays",
    "Bit Manipulation & Math": "bit-manipulation",
    "Dynamic Programming": "dynamic-programming",
    "Graphs": "graph-algorithms",
    "Greedy Algorithms": "greedy-algorithms",
    "Hash Tables": "hashtable",
    "Heaps / Priority Queues": "heap",
    "Linked Lists": "linked-list",
    "Recursion & Backtracking": "backtracking",
    "Searching": "searching-algorithms",
    "Sorting": "sorting-algorithms",
    "Stacks & Queues": "stack",
    "Strings": "strings",
    "Trees": "binary-tree",
    "Two Pointers / Sliding Window": "sliding-window",
}


def _search_query(topic):
    # Unmapped topics fall back to a slug: "Heaps & Tries" -> "heaps-tries".
    tag = TOPIC_TAGS.get(topic) or re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")
    return f"topic:algorithms topic:{tag}"


def _fetch(query):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CodeGrind",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    response = requests.get(
        GITHUB_SEARCH_URL,
        params={
            "q": query,
            "sort": "stars",
            "order": "desc",
            "per_page": RESULTS_PER_TOPIC,
        },
        headers=headers,
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    resources = []
    for repo in response.json()["items"]:
        url = repo.get("html_url") or ""
        # External data goes into an <a href>: only allow real GitHub links.
        if not url.startswith("https://github.com/"):
            continue
        resources.append(
            {
                "name": str(repo.get("full_name") or ""),
                "url": url,
                "description": str(repo.get("description") or "")[:200],
                "stars": int(repo.get("stargazers_count") or 0),
                "language": str(repo.get("language") or ""),
            }
        )
    return resources


def _result(topic, cached, stale=False):
    if cached is None or cached.fetched_at is None:
        return {"topic": topic, "available": False, "stale": False, "resources": []}
    return {
        "topic": topic,
        "available": True,
        "stale": stale,
        "resources": cached.resources,
    }


def topic_resources(topic):
    """{"topic", "available", "stale", "resources"}; never raises.

    stale=True means GitHub couldn't be reached and these are the last
    results saved in the database.
    """
    query = _search_query(topic)
    cached = TopicResourceCache.objects.filter(query=query).first()
    now = timezone.now()

    if cached and cached.fetched_at and now - cached.fetched_at < FRESH_FOR:
        return _result(topic, cached)

    if cached and cached.failed_at and now - cached.failed_at < RETRY_AFTER_FAILURE:
        return _result(topic, cached, stale=True)

    try:
        resources = _fetch(query)
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        logger.warning("GitHub resources unavailable for %r: %s", topic, error)
        cached, _ = TopicResourceCache.objects.update_or_create(
            query=query, defaults={"failed_at": now}
        )
        return _result(topic, cached, stale=True)

    cached, _ = TopicResourceCache.objects.update_or_create(
        query=query,
        defaults={"resources": resources, "fetched_at": now, "failed_at": None},
    )
    return _result(topic, cached)
