"""
Configuration constants for the Natural Language SQL Interface application.

This module contains application-wide constants used for data processing,
particularly for handling nested JSON structures and JSONL file processing.
"""

# Delimiter used to flatten nested object fields into column names
# Example: {"user": {"name": "John"}} becomes {"user__name": "John"}
NESTED_FIELD_DELIMITER = "__"

# Delimiter used to index array elements when flattening
# Example: {"tags": ["a", "b"]} becomes {"tags_0": "a", "tags_1": "b"}
ARRAY_INDEX_DELIMITER = "_"
