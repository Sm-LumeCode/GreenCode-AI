"""
Shared pytest fixtures and test data.
"""
import pytest


@pytest.fixture
def sample_safe_code() -> str:
    return '''def filter_users(users):
    allowed_ids = [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]
    matched = []
    for user in users:
        if 101 in allowed_ids:
            matched.append(user)
    return matched
'''


@pytest.fixture
def sample_mutated_in_loop_code() -> str:
    return '''def process_queue(items):
    seen = [1, 2, 3, 4, 5]
    for item in items:
        if item in seen:
            seen.append(item * 2)
    return seen
'''


@pytest.fixture
def sample_reassigned_in_loop_code() -> str:
    return '''def process_batches(items):
    buffer = [1, 2, 3]
    for item in items:
        if item in buffer:
            buffer = []
    return buffer
'''


@pytest.fixture
def sample_unhashable_elements_code() -> str:
    return '''def check_nested(items):
    targets = [[1, 2], [3, 4], [5, 6]]
    for item in items:
        if item in targets:
            print("Found")
'''


@pytest.fixture
def sample_parameter_uncertain_code() -> str:
    return '''def check_allowed(items, allowed):
    result = []
    for item in items:
        if item in allowed:
            result.append(item)
    return result
'''


@pytest.fixture
def sample_function_call_uncertain_code() -> str:
    return '''def process_with_helper(items):
    allowed = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    for item in items:
        if item in allowed:
            external_helper(allowed)
'''

