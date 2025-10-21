import pytest
import json
import pandas as pd
import sqlite3
import os
import io
from pathlib import Path
from unittest.mock import patch
from core.file_processor import (
    convert_csv_to_sqlite,
    convert_json_to_sqlite,
    convert_jsonl_to_sqlite,
    flatten_json_record,
    discover_all_fields
)


@pytest.fixture
def test_db():
    """Create an in-memory test database"""
    # Create in-memory database
    conn = sqlite3.connect(':memory:')
    
    # Patch the database connection to use our in-memory database
    with patch('core.file_processor.sqlite3.connect') as mock_connect:
        mock_connect.return_value = conn
        yield conn
    
    conn.close()


@pytest.fixture
def test_assets_dir():
    """Get the path to test assets directory"""
    return Path(__file__).parent.parent / "assets"


class TestFileProcessor:
    
    def test_convert_csv_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real CSV file
        csv_file = test_assets_dir / "test_users.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 4  # 4 users in test file
        assert len(result['sample_data']) <= 5  # Should return up to 5 samples
        
        # Verify schema has expected columns (cleaned names)
        assert 'name' in result['schema']
        assert 'age' in result['schema'] 
        assert 'city' in result['schema']
        assert 'email' in result['schema']
        
        # Verify sample data structure and content
        john_data = next((item for item in result['sample_data'] if item['name'] == 'John Doe'), None)
        assert john_data is not None
        assert john_data['age'] == 25
        assert john_data['city'] == 'New York'
        assert john_data['email'] == 'john@example.com'
    
    def test_convert_csv_to_sqlite_column_cleaning(self, test_db, test_assets_dir):
        # Test column name cleaning with real file
        csv_file = test_assets_dir / "column_names.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "test_users"
        result = convert_csv_to_sqlite(csv_data, table_name)
        
        # Verify columns were cleaned in the schema
        assert 'full_name' in result['schema']
        assert 'birth_date' in result['schema']
        assert 'email_address' in result['schema']
        assert 'phone_number' in result['schema']
        
        # Verify sample data has cleaned column names and actual content
        sample = result['sample_data'][0]
        assert 'full_name' in sample
        assert 'birth_date' in sample
        assert 'email_address' in sample
        assert sample['full_name'] == 'John Doe'
        assert sample['birth_date'] == '1990-01-15'
    
    def test_convert_csv_to_sqlite_with_inconsistent_data(self, test_db, test_assets_dir):
        # Test with CSV that has inconsistent row lengths - should raise error
        csv_file = test_assets_dir / "invalid.csv"
        with open(csv_file, 'rb') as f:
            csv_data = f.read()
        
        table_name = "inconsistent_table"
        
        # Pandas will fail on inconsistent CSV data
        with pytest.raises(Exception) as exc_info:
            convert_csv_to_sqlite(csv_data, table_name)
        
        assert "Error converting CSV to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_success(self, test_db, test_assets_dir):
        # Load real JSON file
        json_file = test_assets_dir / "test_products.json"
        with open(json_file, 'rb') as f:
            json_data = f.read()
        
        table_name = "products"
        result = convert_json_to_sqlite(json_data, table_name)
        
        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result
        
        # Test the returned data
        assert result['row_count'] == 3  # 3 products in test file
        assert len(result['sample_data']) == 3
        
        # Verify schema has expected columns
        assert 'id' in result['schema']
        assert 'name' in result['schema']
        assert 'price' in result['schema']
        assert 'category' in result['schema']
        assert 'in_stock' in result['schema']
        
        # Verify sample data structure and content
        laptop_data = next((item for item in result['sample_data'] if item['name'] == 'Laptop'), None)
        assert laptop_data is not None
        assert laptop_data['price'] == 999.99
        assert laptop_data['category'] == 'Electronics'
        assert laptop_data['in_stock'] == True
    
    def test_convert_json_to_sqlite_invalid_json(self):
        # Test with invalid JSON
        json_data = b'invalid json'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "Error converting JSON to SQLite" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_not_array(self):
        # Test with JSON that's not an array
        json_data = b'{"name": "John", "age": 25}'
        table_name = "test_table"
        
        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)
        
        assert "JSON must be an array of objects" in str(exc_info.value)
    
    def test_convert_json_to_sqlite_empty_array(self):
        # Test with empty JSON array
        json_data = b'[]'
        table_name = "test_table"

        with pytest.raises(Exception) as exc_info:
            convert_json_to_sqlite(json_data, table_name)

        assert "JSON array is empty" in str(exc_info.value)


class TestJSONLProcessor:

    def test_flatten_json_record_simple(self):
        # Test basic flattening with no nesting
        record = {"id": 1, "name": "John", "age": 30}
        result = flatten_json_record(record)

        assert result == {"id": 1, "name": "John", "age": 30}

    def test_flatten_json_record_nested(self):
        # Test nested object flattening
        record = {
            "id": 1,
            "user": {
                "name": "John",
                "email": "john@example.com"
            }
        }
        result = flatten_json_record(record)

        assert result == {
            "id": 1,
            "user__name": "John",
            "user__email": "john@example.com"
        }

    def test_flatten_json_record_deeply_nested(self):
        # Test deeply nested structures (3+ levels)
        record = {
            "id": 1,
            "address": {
                "street": "123 Main",
                "city": "NYC",
                "geo": {
                    "lat": 40.7,
                    "lon": -74.0
                }
            }
        }
        result = flatten_json_record(record)

        assert result == {
            "id": 1,
            "address__street": "123 Main",
            "address__city": "NYC",
            "address__geo__lat": 40.7,
            "address__geo__lon": -74.0
        }

    def test_flatten_json_record_arrays(self):
        # Test array indexing
        record = {
            "id": 1,
            "tags": ["admin", "user", "premium"]
        }
        result = flatten_json_record(record)

        assert result == {
            "id": 1,
            "tags_0": "admin",
            "tags_1": "user",
            "tags_2": "premium"
        }

    def test_flatten_json_record_mixed(self):
        # Test mixed nested objects and arrays
        record = {
            "id": 1,
            "user": {"name": "Alice"},
            "tags": ["a", "b"]
        }
        result = flatten_json_record(record)

        assert result == {
            "id": 1,
            "user__name": "Alice",
            "tags_0": "a",
            "tags_1": "b"
        }

    def test_discover_all_fields(self, test_assets_dir):
        # Test field discovery across multiple records
        jsonl_file = test_assets_dir / "test_mixed_schema.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        fields = discover_all_fields(jsonl_data)

        # Should find all unique fields across all records
        assert "id" in fields
        assert "name" in fields
        assert "email" in fields
        assert "phone" in fields
        assert "age" in fields
        assert "city" in fields

    def test_convert_jsonl_to_sqlite_success(self, test_db, test_assets_dir):
        # Test basic JSONL file with nested objects
        jsonl_file = test_assets_dir / "test_events.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "events"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify return structure
        assert result['table_name'] == table_name
        assert 'schema' in result
        assert 'row_count' in result
        assert 'sample_data' in result

        # Verify row count
        assert result['row_count'] == 4

        # Verify nested fields are flattened
        assert 'user__id' in result['schema']
        assert 'user__name' in result['schema']

        # Verify sample data contains flattened fields
        sample = result['sample_data'][0]
        assert 'user__id' in sample
        assert 'user__name' in sample

    def test_convert_jsonl_to_sqlite_with_arrays(self, test_db, test_assets_dir):
        # Test JSONL with arrays that get indexed
        jsonl_file = test_assets_dir / "test_users_nested.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "users_nested"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify array elements are indexed
        schema_keys = list(result['schema'].keys())

        # Check for indexed tags (tags_0, tags_1, etc.)
        tag_columns = [k for k in schema_keys if k.startswith('tags_')]
        assert len(tag_columns) > 0

        # Verify deeply nested geo fields
        assert any('geo__lat' in k for k in schema_keys)
        assert any('geo__lon' in k for k in schema_keys)

    def test_convert_jsonl_to_sqlite_mixed_schema(self, test_db, test_assets_dir):
        # Test records with different fields
        jsonl_file = test_assets_dir / "test_mixed_schema.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "mixed_schema"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # All fields should be present in schema
        schema_keys = list(result['schema'].keys())
        assert 'id' in schema_keys
        assert 'name' in schema_keys
        assert 'email' in schema_keys
        assert 'phone' in schema_keys
        assert 'age' in schema_keys
        assert 'city' in schema_keys

        # Verify row count matches all records
        assert result['row_count'] == 3

    def test_convert_jsonl_to_sqlite_deeply_nested(self, test_db, test_assets_dir):
        # Test 3+ levels of nesting
        jsonl_file = test_assets_dir / "test_users_nested.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "deep_nested"
        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify deeply nested fields exist
        schema_keys = list(result['schema'].keys())
        assert any('address__geo__lat' in k for k in schema_keys)
        assert any('address__geo__lon' in k for k in schema_keys)

    def test_convert_jsonl_to_sqlite_empty_file(self, test_db, test_assets_dir):
        # Test empty JSONL file handling
        jsonl_file = test_assets_dir / "test_empty.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "empty_table"

        with pytest.raises(ValueError) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        assert "JSONL file is empty" in str(exc_info.value)

    def test_convert_jsonl_to_sqlite_invalid_json(self, test_db, test_assets_dir):
        # Test malformed JSON on a line
        jsonl_file = test_assets_dir / "test_invalid.jsonl"
        with open(jsonl_file, 'rb') as f:
            jsonl_data = f.read()

        table_name = "invalid_table"

        # Should raise ValueError for invalid JSON
        with pytest.raises(ValueError) as exc_info:
            convert_jsonl_to_sqlite(jsonl_data, table_name)

        assert "Invalid JSON on line" in str(exc_info.value)

    def test_convert_jsonl_to_sqlite_column_cleaning(self, test_db):
        # Test special characters in field names are cleaned
        jsonl_data = b'{"User-Name": "John", "Email Address": "john@test.com", "Age!": 30}\n'
        table_name = "test_cleaning"

        result = convert_jsonl_to_sqlite(jsonl_data, table_name)

        # Verify column names are cleaned
        schema_keys = list(result['schema'].keys())
        assert 'user_name' in schema_keys
        assert 'email_address' in schema_keys
        assert 'age_' in schema_keys