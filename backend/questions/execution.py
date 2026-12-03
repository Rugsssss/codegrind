import json
import re

from questions import judge0

_CAMEL_BOUNDARY = re.compile(r"(?<!^)(?=[A-Z])")


def snake_case(name):
    """Exercism's canonical-data.json property names are camelCase; Python
    convention (and what we ask users to name their function) is snake_case."""
    return _CAMEL_BOUNDARY.sub("_", name).lower()


def sample_test_cases(question):
    """Test cases safe to show/run in the editor before a real Submit.

    Only is_hidden=False cases. The importer (and migration 0012) make each
    question's first case its public sample; every other case stays hidden.
    """
    return list(question.test_cases.filter(is_hidden=False).order_by("order"))


def generate_stub(test_case):
    """A blank function signature for the editor, inferred from a sample
    test case since Question has no per-language starter code."""
    func_name = snake_case(test_case.property_name)
    params = ", ".join(test_case.input_data.keys())
    return f"def {func_name}({params}):\n    pass\n"


_HARNESS_TEMPLATE = """
{source_code}

if __name__ == "__main__":
    import json, sys
    _input = json.loads(sys.stdin.read())
    try:
        _value = {func_name}(**_input)
        print(json.dumps({{"ok": True, "value": _value}}))
    except Exception as _e:
        print(json.dumps({{"ok": False, "error": f"{{type(_e).__name__}}: {{_e}}", "message": str(_e)}}))
"""


def build_harness(source_code, property_name):
    return _HARNESS_TEMPLATE.format(source_code=source_code, func_name=snake_case(property_name))


def _expects_error(expected_output):
    return isinstance(expected_output, dict) and set(expected_output.keys()) == {"error"}


def _grade(test_case, decoded):
    """decoded is a judge0.decode_result() dict for one test case's run."""
    if decoded["status"] != "Accepted":
        message = decoded["status"]
        if decoded["error"]:
            message += f": {decoded['error']}"
        return {
            "passed": False,
            "actual_output": None,
            "error_message": message,
        }

    try:
        outcome = json.loads(decoded["stdout"])
    except (json.JSONDecodeError, TypeError):
        return {
            "passed": False,
            "actual_output": None,
            "error_message": f"Could not parse output: {decoded['stdout']!r}",
        }

    expects_error = _expects_error(test_case.expected_output)

    if not outcome.get("ok"):
        # An expected error only passes if it's the right one: Exercism's
        # canonical data specifies the exact message (its own Python tests
        # assert on it), so e.g. a NameError from a typo doesn't count.
        passed = (
            expects_error
            and outcome.get("message") == test_case.expected_output["error"]
        )
        error_message = outcome.get("error")
        if expects_error and not passed:
            # Deliberately doesn't echo the expected message (may be a hidden case).
            error_message = f"Raised a different error than expected ({error_message})"
        return {
            "passed": passed,
            "actual_output": None,
            "error_message": error_message,
        }

    if expects_error:
        return {
            "passed": False,
            "actual_output": outcome["value"],
            "error_message": "Expected an error, but a value was returned",
        }

    return {
        "passed": outcome["value"] == test_case.expected_output,
        "actual_output": outcome["value"],
        "error_message": None,
    }


def run_test_cases(language, source_code, test_cases):
    """Runs source_code against each test_case via Judge0 and returns a list of
    {test_case, passed, actual_output, error_message, time_ms} in the same order."""
    test_cases = list(test_cases)
    if not test_cases:
        return []

    # Each test case may exercise a different function, so each gets its own
    # harness; Judge0's batch endpoint still runs them in one round trip.
    stdins = [json.dumps(tc.input_data) for tc in test_cases]
    harnesses = [build_harness(source_code, tc.property_name) for tc in test_cases]

    # judge0.run_batch expects one shared source_code; since harnesses can
    # differ per test case we submit per-harness batches grouped by harness.
    results_by_index = {}
    harness_groups = {}
    for i, harness in enumerate(harnesses):
        harness_groups.setdefault(harness, []).append(i)

    for harness, indices in harness_groups.items():
        group_stdins = [stdins[i] for i in indices]
        raw_results = judge0.run_batch(language, harness, group_stdins)
        for i, raw in zip(indices, raw_results):
            results_by_index[i] = judge0.decode_result(raw)

    graded = []
    for i, test_case in enumerate(test_cases):
        decoded = results_by_index[i]
        outcome = _grade(test_case, decoded)
        graded.append(
            {
                "test_case": test_case,
                "time_ms": int(decoded["time"] * 1000) if decoded["time"] is not None else None,
                **outcome,
            }
        )
    return graded
