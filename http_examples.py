import requests
import json

BASE_URL = "http://localhost:8000"

def put_key(key: str, value: any):
    response = requests.put(
        f"{BASE_URL}/keys/{key}",
        json={"value": value}
    )
    return response.json()

def get_key(key: str):
    response = requests.get(f"{BASE_URL}/keys/{key}")
    if response.status_code == 404:
        return None
    return response.json()

def delete_key(key: str):
    response = requests.delete(f"{BASE_URL}/keys/{key}")
    return response.json()

def key_exists(key: str):
    response = requests.get(f"{BASE_URL}/keys/{key}/exists")
    return response.json()

def get_size():
    response = requests.get(f"{BASE_URL}/size")
    return response.json()

def list_keys():
    response = requests.get(f"{BASE_URL}/keys")
    return response.json()

def clear_store():
    response = requests.post(f"{BASE_URL}/clear")
    return response.json()

def execute_transaction(operations: list):
    response = requests.post(
        f"{BASE_URL}/transaction",
        json={"operations": operations}
    )
    return response.json()

if __name__ == "__main__":
    print("=== Basic Operations ===\n")
    
    put_key("name", "Alice")
    put_key("age", 30)
    put_key("city", "New York")
    
    print("Get name:", get_key("name"))
    print("Get age:", get_key("age"))
    print("Get city:", get_key("city"))
    print("Store size:", get_size())
    print("Key exists:", key_exists("name"))
    print("All keys:", list_keys())
    
    print("\n=== Transaction Example ===\n")
    
    result = execute_transaction([
        {"op": "PUT", "key": "account1", "value": 100},
        {"op": "PUT", "key": "account2", "value": 200},
        {"op": "GET", "key": "account1"},
        {"op": "GET", "key": "account2"},
        {"op": "EXISTS", "key": "account1"}
    ])
    
    print("Transaction result:")
    print(json.dumps(result, indent=2))
    
    print("\n=== Complex Transaction ===\n")
    
    result = execute_transaction([
        {"op": "PUT", "key": "user1", "value": {"name": "Alice", "age": 30}},
        {"op": "PUT", "key": "user2", "value": {"name": "Bob", "age": 25}},
        {"op": "GET", "key": "user1"},
        {"op": "DELETE", "key": "user2"},
        {"op": "EXISTS", "key": "user2"}
    ])
    
    print("Complex transaction result:")
    print(json.dumps(result, indent=2))
    
    print("\n=== After Transaction ===\n")
    print("Get account1:", get_key("account1"))
    print("Get account2:", get_key("account2"))
    print("Get user1:", get_key("user1"))
    print("Get user2:", get_key("user2"))
    print("Store size:", get_size())


