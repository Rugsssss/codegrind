import base64
import os
import time

import requests

JUDGE0_API_URL = os.getenv("JUDGE0_API_URL", "https://judge0-ce.p.rapidapi.com")
JUDGE0_API_KEY = os.getenv("JUDGE0_API_KEY", "")
JUDGE0_API_HOST = os.getenv("JUDGE0_API_HOST", "judge0-ce.p.rapidapi.com")

# Python only for now. 
LANGUAGE_IDS = {
    "python": 71,
}

# Judge0 statuses 1 and 2 are "In Queue" / "Processing".
_UNFINISHED_STATUSES = (1, 2)


class Judge0Error(Exception):
    """Judge0 couldn't be reached, errored, or returned something unusable."""


def _headers():
    return {
        "content-type": "application/json",
        "X-RapidAPI-Key": JUDGE0_API_KEY,
        "X-RapidAPI-Host": JUDGE0_API_HOST,
    }


def _b64(text):
    return base64.b64encode((text or "").encode()).decode()


def _unb64(text):
    if not text:
        return ""
    return base64.b64decode(text).decode(errors="replace")


def run_batch(language, source_code, stdins):
    """Submit one Judge0 batch (one submission per stdin) and return raw results."""
    language_id = LANGUAGE_IDS.get(language)
    if language_id is None:
        raise ValueError(f"Unsupported language: {language}")

    submissions = [
        {
            "language_id": language_id,
            "source_code": _b64(source_code),
            "stdin": _b64(stdin),
        }
        for stdin in stdins
    ]

    try:
        resp = requests.post(
            f"{JUDGE0_API_URL}/submissions/batch",
            params={"base64_encoded": "true", "wait": "true"},
            headers=_headers(),
            json={"submissions": submissions},
            timeout=30,
        )
        resp.raise_for_status()
        tokens = [item["token"] for item in resp.json()]

        return _poll_until_done(tokens)
    except Judge0Error:
        raise
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        # Network failure, HTTP error, non-JSON body, or unexpected JSON shape.
        raise Judge0Error(str(error)) from error


def _poll_until_done(tokens, max_attempts=10, delay_seconds=1):
    submissions = []
    for _ in range(max_attempts):
        resp = requests.get(
            f"{JUDGE0_API_URL}/submissions/batch",
            params={
                "tokens": ",".join(tokens),
                "base64_encoded": "true",
                "fields": "status,stdout,stderr,time,memory,compile_output",
            },
            headers=_headers(),
            timeout=30,
        )
        resp.raise_for_status()
        submissions = resp.json()["submissions"]
        if all(item["status"]["id"] not in _UNFINISHED_STATUSES for item in submissions):
            return submissions
        time.sleep(delay_seconds)
    raise Judge0Error("Timed out waiting for Judge0 to finish running the code.")


def decode_result(result):
    return {
        "status": result.get("status", {}).get("description", "Unknown"),
        "stdout": _unb64(result.get("stdout")).strip(),
        "error": _unb64(result.get("stderr")) or _unb64(result.get("compile_output")) or None,
        "time": float(result["time"]) if result.get("time") else None,
        "memory": result.get("memory"),
    }
