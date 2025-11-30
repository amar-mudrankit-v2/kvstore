# HTTP API Examples

## Basic Operations

### Store a key-value pair
```bash
curl -X PUT "http://localhost:8000/keys/name" \
  -H "Content-Type: application/json" \
  -d '{"value": "Alice"}'
```

### Get a value by key
```bash
curl -X GET "http://localhost:8000/keys/name"
```

### Delete a key
```bash
curl -X DELETE "http://localhost:8000/keys/name"
```

### Check if a key exists
```bash
curl -X GET "http://localhost:8000/keys/name/exists"
```

### Get store size
```bash
curl -X GET "http://localhost:8000/size"
```

### List all keys
```bash
curl -X GET "http://localhost:8000/keys"
```

### Clear all data
```bash
curl -X POST "http://localhost:8000/clear"
```

## Transaction Examples

### Execute a transaction with multiple operations
```bash
curl -X POST "http://localhost:8000/transaction" \
  -H "Content-Type: application/json" \
  -d '{
    "operations": [
      {"op": "PUT", "key": "account1", "value": 100},
      {"op": "PUT", "key": "account2", "value": 200},
      {"op": "GET", "key": "account1"},
      {"op": "GET", "key": "account2"}
    ]
  }'
```

### Transaction with mixed operations
```bash
curl -X POST "http://localhost:8000/transaction" \
  -H "Content-Type: application/json" \
  -d '{
    "operations": [
      {"op": "PUT", "key": "user1", "value": {"name": "Alice", "age": 30}},
      {"op": "PUT", "key": "user2", "value": {"name": "Bob", "age": 25}},
      {"op": "EXISTS", "key": "user1"},
      {"op": "DELETE", "key": "user2"},
      {"op": "GET", "key": "user1"}
    ]
  }'
```

### Transaction with string values
```bash
curl -X POST "http://localhost:8000/transaction" \
  -H "Content-Type: application/json" \
  -d '{
    "operations": [
      {"op": "PUT", "key": "city", "value": "New York"},
      {"op": "PUT", "key": "country", "value": "USA"},
      {"op": "PUT", "key": "zip", "value": "10001"},
      {"op": "GET", "key": "city"}
    ]
  }'
```

### Transaction with numeric values
```bash
curl -X POST "http://localhost:8000/transaction" \
  -H "Content-Type: application/json" \
  -d '{
    "operations": [
      {"op": "PUT", "key": "balance", "value": 1000.50},
      {"op": "PUT", "key": "count", "value": 42},
      {"op": "GET", "key": "balance"}
    ]
  }'
```

## Complete Workflow Example

```bash
# 1. Store some initial data
curl -X PUT "http://localhost:8000/keys/name" \
  -H "Content-Type: application/json" \
  -d '{"value": "Alice"}'

curl -X PUT "http://localhost:8000/keys/age" \
  -H "Content-Type: application/json" \
  -d '{"value": 30}'

# 2. Get the data
curl -X GET "http://localhost:8000/keys/name"
curl -X GET "http://localhost:8000/keys/age"

# 3. Check existence
curl -X GET "http://localhost:8000/keys/name/exists"

# 4. Execute an atomic transaction
curl -X POST "http://localhost:8000/transaction" \
  -H "Content-Type: application/json" \
  -d '{
    "operations": [
      {"op": "PUT", "key": "city", "value": "New York"},
      {"op": "PUT", "key": "country", "value": "USA"},
      {"op": "GET", "key": "name"}
    ]
  }'

# 5. List all keys
curl -X GET "http://localhost:8000/keys"

# 6. Get store size
curl -X GET "http://localhost:8000/size"

# 7. Delete a key
curl -X DELETE "http://localhost:8000/keys/city"

# 8. Verify deletion
curl -X GET "http://localhost:8000/keys/city"
```

