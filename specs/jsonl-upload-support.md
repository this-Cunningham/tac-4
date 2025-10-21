# Feature: JSONL File Upload Support

## Feature Description
Add support for uploading JSONL (JSON Lines) files to the Natural Language SQL Interface application. JSONL files contain one JSON object per line and are commonly used for streaming data and large datasets. This feature will allow users to upload JSONL files just like CSV and JSON files, with automatic flattening of nested objects and arrays into a single relational table. Nested fields will be concatenated with a configurable delimiter (`__`), and list items will be indexed with a suffix (`_0`, `_1`, etc.). The entire JSONL file will be scanned to discover all possible fields across all records before creating the table schema, ensuring no data is lost due to schema variations between records.

## User Story
As a data analyst
I want to upload JSONL files containing structured data
So that I can query datasets with nested structures and varying schemas using natural language

## Problem Statement
Currently, the application only supports CSV and JSON array uploads. Many real-world datasets, especially from APIs and log files, are distributed in JSONL format where each line is a separate JSON object. Users cannot upload these files without manual conversion. Additionally, nested objects and arrays in JSON data cannot be properly represented in a flat relational table structure, limiting the types of data that can be queried. The current JSON upload also assumes a consistent schema across all records, which may not be true for JSONL files where different records can have different fields.

## Solution Statement
Extend the file upload functionality to recognize and process JSONL files by reading them line-by-line, collecting all unique fields across all records, and flattening nested structures into column names using a double underscore (`__`) delimiter for nested objects and indexed suffixes (`_0`, `_1`, etc.) for array elements. Store the delimiter as a constant in a new configuration file for easy updates. This approach ensures all data from complex JSONL files can be loaded into SQLite tables and queried using the existing natural language interface. The UI will be updated to indicate JSONL support alongside CSV and JSON.

## Relevant Files
Use these files to implement the feature:

**Server-side files:**
- `app/server/core/file_processor.py` - Add `convert_jsonl_to_sqlite` function with nested field flattening logic. Uses the existing sanitization and security patterns from `convert_csv_to_sqlite` and `convert_json_to_sqlite`. This is the core file where JSONL processing logic will be implemented.
- `app/server/server.py` - Update `/api/upload` endpoint to accept `.jsonl` files in addition to `.csv` and `.json`. The file type detection logic at line 77-78 needs to be extended to include `.jsonl` handling.
- `app/server/core/data_models.py` - No changes needed; existing `FileUploadResponse` model supports JSONL uploads.

**Client-side files:**
- `app/client/src/main.ts` - Update file upload UI messaging to mention JSONL support. Specifically, update the drop zone text and any file type validation messages around lines 56-89 where file upload is handled.
- `app/client/index.html` - Update upload modal text to indicate `.jsonl` files are supported. The modal contains instructions that currently say "CSV and JSON" which needs to include JSONL.

**Test files:**
- `app/server/tests/core/test_file_processor.py` - Add comprehensive test cases for JSONL file processing including nested objects, arrays, varying schemas, and edge cases.
- `app/server/tests/assets/` - Add test JSONL files with various structures to validate the implementation.

### New Files
- `app/server/core/constants.py` - New file to store configuration constants including the nested field delimiter (`NESTED_FIELD_DELIMITER = "__"`) and array index delimiter (`ARRAY_INDEX_DELIMITER = "_"`). This provides a central location for configuration values that may need to be updated.
- `app/server/tests/assets/test_events.jsonl` - Test file with basic JSONL data including nested objects
- `app/server/tests/assets/test_users_nested.jsonl` - Test file with deeply nested structures and arrays
- `app/server/tests/assets/test_mixed_schema.jsonl` - Test file with varying schemas across records
- `app/server/tests/assets/test_empty.jsonl` - Test file with empty content for edge case testing

## Implementation Plan
### Phase 1: Foundation
Create the constants configuration file to store delimiter values that will be used throughout the JSONL processing logic. Set up the test infrastructure with sample JSONL files covering various data structures including nested objects, arrays, varying schemas, and edge cases.

### Phase 2: Core Implementation
Implement the JSONL processing logic in `file_processor.py` with functions to scan all records for field discovery, flatten nested structures recursively, handle arrays with indexed suffixes, and convert the processed data into a SQLite table. Ensure all existing security patterns (identifier validation, SQL injection protection) are maintained.

### Phase 3: Integration
Update the server endpoint to handle JSONL file uploads, update the client UI to communicate JSONL support to users, and thoroughly test the end-to-end flow from file upload to table creation to natural language querying. Ensure zero regressions in existing CSV and JSON upload functionality.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### Create Constants Configuration File
- Create `app/server/core/constants.py` with the following constants:
  - `NESTED_FIELD_DELIMITER = "__"` - Delimiter for nested object fields
  - `ARRAY_INDEX_DELIMITER = "_"` - Delimiter for array element indexing
  - Add module-level docstring explaining the purpose of each constant
- Write unit tests to verify constants are importable and have expected values

### Create Test JSONL Files
- Create `app/server/tests/assets/test_events.jsonl` with 3-4 records containing basic nested objects:
  - Example: `{"event": "login", "user": {"id": 1, "name": "John"}, "timestamp": "2024-01-01T10:00:00Z"}`
  - Include at least one record with different nested structure to test schema discovery
- Create `app/server/tests/assets/test_users_nested.jsonl` with deeply nested structures (3+ levels) and arrays:
  - Example: `{"id": 1, "name": "Alice", "address": {"street": "123 Main", "city": "NYC", "geo": {"lat": 40.7, "lon": -74.0}}, "tags": ["admin", "user"]}`
  - Include varying array lengths across records
- Create `app/server/tests/assets/test_mixed_schema.jsonl` with records having different fields:
  - First record: `{"id": 1, "name": "Alice", "email": "alice@test.com"}`
  - Second record: `{"id": 2, "name": "Bob", "phone": "555-1234"}`
  - Third record: `{"id": 3, "age": 30, "city": "NYC"}`
- Create `app/server/tests/assets/test_empty.jsonl` as an empty file
- Create `app/server/tests/assets/test_invalid.jsonl` with malformed JSON on one line

### Implement Field Discovery Function
- Add `discover_all_fields` function in `file_processor.py` that:
  - Takes JSONL content as bytes
  - Reads line by line and parses each JSON object
  - Recursively discovers all fields including nested ones
  - Returns a set of all flattened field names found across all records
  - Handles empty lines and malformed JSON gracefully with proper error messages
- Write unit tests for `discover_all_fields` with various JSONL structures

### Implement Field Flattening Function
- Add `flatten_json_record` function in `file_processor.py` that:
  - Takes a single JSON object and returns a flattened dictionary
  - Uses `NESTED_FIELD_DELIMITER` from constants for nested objects
  - Uses `ARRAY_INDEX_DELIMITER` with numeric indices for array elements
  - Handles nested arrays and objects recursively
  - Converts all values to strings or appropriate SQLite-compatible types
  - Example: `{"user": {"name": "John"}}` becomes `{"user__name": "John"}`
  - Example: `{"tags": ["a", "b"]}` becomes `{"tags_0": "a", "tags_1": "b"}`
- Write unit tests for `flatten_json_record` with nested objects, arrays, and primitives

### Implement JSONL to SQLite Conversion
- Add `convert_jsonl_to_sqlite` function in `file_processor.py` that:
  - Validates and sanitizes table name using existing `sanitize_table_name` function
  - Calls `discover_all_fields` to get complete schema
  - Reads JSONL line by line and flattens each record using `flatten_json_record`
  - Creates a pandas DataFrame with all discovered columns
  - Cleans column names (lowercase, replace special chars with underscores)
  - Writes DataFrame to SQLite using existing patterns from `convert_csv_to_sqlite`
  - Returns same structure as other conversion functions: table_name, schema, row_count, sample_data
  - Uses `execute_query_safely` for all database operations
- Handle edge cases:
  - Empty JSONL files
  - Single-line JSONL files
  - Records with null values
  - Very long field names (truncate if needed)
- Write comprehensive unit tests for `convert_jsonl_to_sqlite`

### Update Server Upload Endpoint
- Modify `server.py` `/api/upload` endpoint (line 77-78) to accept `.jsonl` files:
  - Update file extension validation to include `.jsonl`
  - Add conditional logic to call `convert_jsonl_to_sqlite` when file ends with `.jsonl`
  - Maintain existing error handling and logging patterns
- Test endpoint with Postman or curl to verify JSONL uploads work

### Write JSONL Processing Tests
- Add test class `TestJSONLProcessor` in `test_file_processor.py` with tests for:
  - `test_convert_jsonl_to_sqlite_success` - Basic JSONL file with nested objects
  - `test_convert_jsonl_to_sqlite_with_arrays` - JSONL with arrays that get indexed
  - `test_convert_jsonl_to_sqlite_mixed_schema` - Records with different fields
  - `test_convert_jsonl_to_sqlite_deeply_nested` - 3+ levels of nesting
  - `test_convert_jsonl_to_sqlite_empty_file` - Empty JSONL file handling
  - `test_convert_jsonl_to_sqlite_invalid_json` - Malformed JSON on a line
  - `test_convert_jsonl_to_sqlite_column_cleaning` - Special characters in field names
  - `test_flatten_json_record_simple` - Basic flattening test
  - `test_flatten_json_record_nested` - Multi-level nesting
  - `test_flatten_json_record_arrays` - Array indexing
  - `test_discover_all_fields` - Field discovery across multiple records
- All tests should use the `test_db` fixture and test assets
- Run tests with `cd app/server && uv run pytest tests/core/test_file_processor.py -v -k jsonl`

### Update Client UI Text
- Update `app/client/index.html` upload modal to mention JSONL:
  - Find the text that says "Upload your CSV or JSON files" and change to "Upload your CSV, JSON, or JSONL files"
  - Update any file type descriptions to include JSONL format
  - Add a brief note: "JSONL files (one JSON object per line) are supported with automatic schema detection"
- Update `app/client/src/main.ts` file upload validation if needed:
  - Verify drop zone accepts `.jsonl` files
  - Update any file type messaging in the `handleFileUpload` function

### Update README Documentation
- Update `README.md` to mention JSONL support:
  - Line 8: Change "📁 Drag-and-drop file upload (.csv and .json)" to "📁 Drag-and-drop file upload (.csv, .json, and .jsonl)"
  - Line 86: Update file format list to include ".jsonl files"
  - Add a brief note about nested field flattening behavior in the Usage section
  - Add example showing how nested fields are represented (e.g., `user.name` becomes `user__name`)

### Security Validation
- Review `convert_jsonl_to_sqlite` to ensure it uses:
  - `sanitize_table_name` for table name validation
  - `execute_query_safely` for all SQL operations
  - `validate_identifier` where appropriate
  - Proper error handling to avoid exposing sensitive information
- Run security tests: `cd app/server && uv run pytest tests/test_sql_injection.py -v`
- Ensure no SQL injection vulnerabilities in JSONL processing logic

### Integration Testing
- Test complete flow from JSONL upload to query:
  - Upload a test JSONL file via the UI
  - Verify table appears in the tables list with correct schema
  - Run a natural language query against the uploaded table
  - Verify nested fields are queryable (e.g., "show me all users where user__name is John")
  - Test with files containing various nested structures
- Test error scenarios:
  - Upload invalid JSONL file (malformed JSON)
  - Upload empty JSONL file
  - Upload very large JSONL file (10k+ lines) to test performance
- Verify existing CSV and JSON uploads still work correctly (regression testing)

### Performance Testing
- Test with large JSONL files (10k+ records) to identify performance bottlenecks
- Profile memory usage during JSONL processing
- Optimize line-by-line processing if needed for memory efficiency
- Consider adding progress indication for large file uploads
- Document any performance limitations in the README

### Final Validation and Cleanup
- Run all validation commands listed below
- Fix any failing tests or regressions
- Review code for consistency with existing patterns
- Ensure all error messages are user-friendly
- Verify logging statements are added for JSONL operations
- Clean up any debug code or commented-out sections
- Run linting/formatting if available

## Testing Strategy
### Unit Tests
- Test `discover_all_fields` with varying schemas, empty files, and malformed JSON
- Test `flatten_json_record` with nested objects at various depths (1-5 levels)
- Test `flatten_json_record` with arrays of different lengths and types
- Test `flatten_json_record` with mixed nested objects and arrays
- Test `convert_jsonl_to_sqlite` with all test asset files
- Test column name cleaning with special characters and spaces
- Test error handling for malformed JSONL files
- Test delimiter constants are used correctly throughout

### Integration Tests
- Test full upload flow: JSONL file → SQLite table → natural language query → results
- Test concurrent uploads of different file types (CSV, JSON, JSONL)
- Test uploading JSONL file with same name twice (should overwrite)
- Test querying nested fields using flattened column names
- Test UI displays correct schema information for JSONL uploads
- Test error messages propagate correctly to UI

### Edge Cases
- Empty JSONL file (0 lines)
- Single-line JSONL file
- JSONL file with only one field across all records
- JSONL file with 100+ unique fields (wide schema)
- Deeply nested objects (5+ levels deep)
- Arrays with 20+ elements
- Records with null values for nested fields
- Records with empty objects or arrays
- JSONL file with inconsistent data types for same field
- Very long field names (100+ characters)
- Field names with special characters, unicode, emojis
- JSONL file with mixed line endings (CRLF, LF)
- Large JSONL files (100MB+) - memory and performance testing
- Malformed JSON on specific lines (test error reporting)

## Acceptance Criteria
- Users can upload JSONL files via drag-and-drop or file browser
- JSONL files are processed line-by-line to discover all possible fields
- Nested objects are flattened with `__` delimiter (e.g., `user__name`)
- Array elements are indexed with delimiter and index (e.g., `tags_0`, `tags_1`)
- Delimiter constants are stored in `core/constants.py` and used throughout
- One JSONL file creates one SQLite table, just like CSV/JSON uploads
- The UI clearly indicates that JSONL files are supported
- All existing CSV and JSON upload functionality continues to work without regression
- Security measures (SQL injection protection, identifier validation) are maintained
- Error messages are clear and helpful when JSONL uploads fail
- Test assets include multiple JSONL files covering different scenarios
- Comprehensive unit and integration tests pass
- Documentation is updated to describe JSONL support and nested field behavior
- Performance is acceptable for JSONL files with 10k+ records

## Validation Commands
Execute every command to validate the feature works correctly with zero regressions.

- `cd app/server && uv run pytest tests/core/test_file_processor.py -v` - Run all file processor tests including new JSONL tests
- `cd app/server && uv run pytest tests/core/test_file_processor.py -v -k jsonl` - Run only JSONL-specific tests
- `cd app/server && uv run pytest tests/test_sql_injection.py -v` - Verify SQL injection protection still works
- `cd app/server && uv run pytest` - Run all server tests to ensure zero regressions
- `cd scripts && ./start.sh` - Start the application and manually test:
  - Upload a JSONL file via the UI and verify table creation
  - Check that nested fields appear as flattened columns (e.g., `user__name`)
  - Run natural language queries against the JSONL-generated table
  - Upload CSV and JSON files to ensure they still work
  - Test error handling with invalid JSONL files
  - Verify UI text mentions JSONL support
- Test with sample JSONL files in `tests/assets/` directory:
  - Upload `test_events.jsonl` and query nested event data
  - Upload `test_users_nested.jsonl` and query deeply nested fields
  - Upload `test_mixed_schema.jsonl` and verify all fields are captured
- Manual security testing:
  - Try uploading JSONL with malicious table names
  - Try uploading JSONL with SQL injection attempts in field names
  - Verify all identifiers are properly validated and sanitized

## Notes
- JSONL format is line-delimited JSON, meaning each line is a complete JSON object (not an array)
- The main advantage over regular JSON arrays is that JSONL can be streamed and processed line-by-line
- Scanning the entire file before processing ensures we capture all fields even if they only appear in later records
- The double underscore (`__`) delimiter is chosen because it's unlikely to appear in natural field names
- Array indexing starts at 0 to match common programming conventions
- Very large arrays (100+ elements) will create many columns; consider documenting recommended limits
- If a field appears as both a scalar and an object/array in different records, the last type encountered wins
- Future enhancements could include:
  - Configurable delimiters via environment variables
  - Option to skip nested flattening and store as JSON strings
  - Streaming upload for very large JSONL files (chunked processing)
  - Schema inference with type hints (e.g., detect dates, numbers)
  - Support for nested array of objects (complex flattening)
- Consider adding a UI preview of flattened schema before finalizing the upload
- The implementation uses only Python standard library plus existing dependencies (pandas, sqlite3)
- No new dependencies are required for this feature
