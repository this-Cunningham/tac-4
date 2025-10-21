import json
import pandas as pd
import sqlite3
import io
import re
from typing import Dict, Any, List, Set
from .sql_security import (
    execute_query_safely,
    validate_identifier,
    SQLSecurityError
)
from .constants import NESTED_FIELD_DELIMITER, ARRAY_INDEX_DELIMITER

def sanitize_table_name(table_name: str) -> str:
    """
    Sanitize table name for SQLite by removing/replacing bad characters
    and validating against SQL injection
    """
    # Remove file extension if present
    if '.' in table_name:
        table_name = table_name.rsplit('.', 1)[0]
    
    # Replace bad characters with underscores
    sanitized = re.sub(r'[^a-zA-Z0-9_]', '_', table_name)
    
    # Ensure it starts with a letter or underscore
    if sanitized and not sanitized[0].isalpha() and sanitized[0] != '_':
        sanitized = '_' + sanitized
    
    # Ensure it's not empty
    if not sanitized:
        sanitized = 'table'
    
    # Validate the sanitized name
    try:
        validate_identifier(sanitized, "table")
    except SQLSecurityError:
        # If validation fails, use a safe default
        sanitized = f"table_{hash(table_name) % 100000}"
    
    return sanitized

def convert_csv_to_sqlite(csv_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert CSV file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Read CSV into pandas DataFrame
        df = pd.read_csv(io.BytesIO(csv_content))
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting CSV to SQLite: {str(e)}")

def convert_json_to_sqlite(json_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSON file content to SQLite table
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)
        
        # Parse JSON
        data = json.loads(json_content.decode('utf-8'))
        
        # Ensure it's a list of objects
        if not isinstance(data, list):
            raise ValueError("JSON must be an array of objects")
        
        if not data:
            raise ValueError("JSON array is empty")
        
        # Convert to pandas DataFrame
        df = pd.DataFrame(data)
        
        # Clean column names
        df.columns = [col.lower().replace(' ', '_').replace('-', '_') for col in df.columns]
        
        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")
        
        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)
        
        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()
        
        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type
        
        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]
        
        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]
        
        conn.close()
        
        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }
        
    except Exception as e:
        raise Exception(f"Error converting JSON to SQLite: {str(e)}")

def flatten_json_record(obj: Any, parent_key: str = '') -> Dict[str, Any]:
    """
    Recursively flatten a nested JSON object into a flat dictionary.

    Nested objects are flattened using NESTED_FIELD_DELIMITER (e.g., user__name).
    Arrays are flattened with indexed keys using ARRAY_INDEX_DELIMITER (e.g., tags_0, tags_1).

    Args:
        obj: The JSON object to flatten (can be dict, list, or primitive)
        parent_key: The parent key prefix for nested fields

    Returns:
        A flat dictionary with concatenated keys
    """
    items = {}

    if isinstance(obj, dict):
        for key, value in obj.items():
            new_key = f"{parent_key}{NESTED_FIELD_DELIMITER}{key}" if parent_key else key

            if isinstance(value, dict):
                # Recursively flatten nested dictionaries
                items.update(flatten_json_record(value, new_key))
            elif isinstance(value, list):
                # Flatten arrays with indexed keys
                for i, item in enumerate(value):
                    array_key = f"{new_key}{ARRAY_INDEX_DELIMITER}{i}"
                    if isinstance(item, (dict, list)):
                        items.update(flatten_json_record(item, array_key))
                    else:
                        items[array_key] = item
            else:
                # Primitive value
                items[new_key] = value

    elif isinstance(obj, list):
        # Handle list at root level
        for i, item in enumerate(obj):
            array_key = f"{parent_key}{ARRAY_INDEX_DELIMITER}{i}" if parent_key else str(i)
            if isinstance(item, (dict, list)):
                items.update(flatten_json_record(item, array_key))
            else:
                items[array_key] = item
    else:
        # Primitive value at root
        items[parent_key if parent_key else 'value'] = obj

    return items

def discover_all_fields(jsonl_content: bytes) -> Set[str]:
    """
    Scan all records in a JSONL file to discover all possible fields.

    This function reads the JSONL file line by line, parses each JSON object,
    flattens it to discover all field names, and returns a set of all unique
    field names found across all records.

    Args:
        jsonl_content: The JSONL file content as bytes

    Returns:
        A set of all flattened field names found in the file

    Raises:
        ValueError: If the file contains invalid JSON on any line
    """
    all_fields = set()

    try:
        content = jsonl_content.decode('utf-8')
    except UnicodeDecodeError as e:
        raise ValueError(f"Invalid UTF-8 encoding in JSONL file: {str(e)}")

    lines = content.strip().split('\n')

    for line_num, line in enumerate(lines, start=1):
        line = line.strip()

        # Skip empty lines
        if not line:
            continue

        try:
            record = json.loads(line)
            flattened = flatten_json_record(record)
            all_fields.update(flattened.keys())
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON on line {line_num}: {str(e)}")

    return all_fields

def convert_jsonl_to_sqlite(jsonl_content: bytes, table_name: str) -> Dict[str, Any]:
    """
    Convert JSONL file content to SQLite table with nested field flattening.

    This function processes JSONL files by:
    1. Discovering all possible fields across all records
    2. Flattening nested objects and arrays into column names
    3. Creating a SQLite table with all discovered columns

    Args:
        jsonl_content: The JSONL file content as bytes
        table_name: The desired table name

    Returns:
        Dictionary containing table_name, schema, row_count, and sample_data

    Raises:
        ValueError: If the file is empty or contains invalid JSON
        Exception: For other processing errors
    """
    try:
        # Sanitize table name
        table_name = sanitize_table_name(table_name)

        # Check if file is empty
        if not jsonl_content or not jsonl_content.strip():
            raise ValueError("JSONL file is empty")

        # Discover all fields across all records
        all_fields = discover_all_fields(jsonl_content)

        if not all_fields:
            raise ValueError("No valid records found in JSONL file")

        # Parse and flatten all records
        records = []
        content = jsonl_content.decode('utf-8')
        lines = content.strip().split('\n')

        for line in lines:
            line = line.strip()
            if not line:
                continue

            try:
                record = json.loads(line)
                flattened = flatten_json_record(record)

                # Ensure all fields are present (fill missing with None)
                complete_record = {field: flattened.get(field) for field in all_fields}
                records.append(complete_record)
            except json.JSONDecodeError:
                # Skip invalid lines (already validated in discover_all_fields)
                continue

        if not records:
            raise ValueError("No valid records to process")

        # Convert to pandas DataFrame
        df = pd.DataFrame(records)

        # Clean column names (lowercase, replace special chars with underscores)
        df.columns = [
            re.sub(r'[^a-z0-9_]', '_', col.lower())
            for col in df.columns
        ]

        # Truncate very long column names (SQLite has limits)
        df.columns = [col[:128] for col in df.columns]

        # Connect to SQLite database
        conn = sqlite3.connect("db/database.db")

        # Write DataFrame to SQLite
        df.to_sql(table_name, conn, if_exists='replace', index=False)

        # Get schema information using safe query execution
        cursor_info = execute_query_safely(
            conn,
            "PRAGMA table_info({table})",
            identifier_params={'table': table_name}
        )
        columns_info = cursor_info.fetchall()

        schema = {}
        for col in columns_info:
            schema[col[1]] = col[2]  # column_name: data_type

        # Get sample data using safe query execution
        cursor_sample = execute_query_safely(
            conn,
            "SELECT * FROM {table} LIMIT 5",
            identifier_params={'table': table_name}
        )
        sample_rows = cursor_sample.fetchall()
        column_names = [col[1] for col in columns_info]
        sample_data = [dict(zip(column_names, row)) for row in sample_rows]

        # Get row count using safe query execution
        cursor_count = execute_query_safely(
            conn,
            "SELECT COUNT(*) FROM {table}",
            identifier_params={'table': table_name}
        )
        row_count = cursor_count.fetchone()[0]

        conn.close()

        return {
            'table_name': table_name,
            'schema': schema,
            'row_count': row_count,
            'sample_data': sample_data
        }

    except ValueError as e:
        raise e
    except Exception as e:
        raise Exception(f"Error converting JSONL to SQLite: {str(e)}")