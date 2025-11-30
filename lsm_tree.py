from typing import Optional, Dict, Any, List, Tuple
from collections import OrderedDict
import json
import os
import threading


class WriteAheadLog:
    def __init__(self, log_file: str = "wal.log"):
        self.log_file = log_file
        self._file = None
        self._open()
    
    def _open(self):
        self._file = open(self.log_file, "a")
    
    def write_put(self, key: str, value: Any) -> None:
        entry = {"op": "PUT", "key": key, "value": value}
        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
    
    def write_delete(self, key: str) -> None:
        entry = {"op": "DELETE", "key": key}
        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
    
    def write_transaction_begin(self, tx_id: str) -> None:
        entry = {"op": "TX_BEGIN", "tx_id": tx_id}
        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
    
    def write_transaction_commit(self, tx_id: str) -> None:
        entry = {"op": "TX_COMMIT", "tx_id": tx_id}
        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
    
    def write_transaction_rollback(self, tx_id: str) -> None:
        entry = {"op": "TX_ROLLBACK", "tx_id": tx_id}
        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()
        os.fsync(self._file.fileno())
    
    def replay(self, store) -> None:
        if not os.path.exists(self.log_file):
            return
        
        current_tx = None
        tx_operations = []
        
        with open(self.log_file, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    op = entry.get("op")
                    
                    if op == "TX_BEGIN":
                        current_tx = entry.get("tx_id")
                        tx_operations = []
                    elif op == "TX_COMMIT":
                        if current_tx == entry.get("tx_id"):
                            for tx_op in tx_operations:
                                if tx_op["op"] == "PUT":
                                    store.memtable.put(tx_op["key"], tx_op["value"])
                                elif tx_op["op"] == "DELETE":
                                    store.memtable.put(tx_op["key"], store._tombstone)
                            current_tx = None
                            tx_operations = []
                    elif op == "TX_ROLLBACK":
                        if current_tx == entry.get("tx_id"):
                            current_tx = None
                            tx_operations = []
                    elif op == "PUT":
                        if current_tx:
                            tx_operations.append({"op": "PUT", "key": entry.get("key"), "value": entry.get("value")})
                        else:
                            store.memtable.put(entry.get("key"), entry.get("value"))
                    elif op == "DELETE":
                        if current_tx:
                            tx_operations.append({"op": "DELETE", "key": entry.get("key")})
                        else:
                            store.memtable.put(entry.get("key"), store._tombstone)
                except (json.JSONDecodeError, KeyError):
                    continue
    
    def clear(self) -> None:
        self._file.close()
        if os.path.exists(self.log_file):
            os.remove(self.log_file)
        self._open()
    
    def close(self) -> None:
        if self._file:
            self._file.close()


class MemTable:
    def __init__(self, max_size: int = 1000):
        self._data: OrderedDict[str, Any] = OrderedDict()
        self.max_size = max_size
    
    def put(self, key: str, value: Any) -> None:
        self._data[key] = value
    
    def get(self, key: str) -> Optional[Any]:
        return self._data.get(key)
    
    def delete(self, key: str) -> None:
        if key in self._data:
            del self._data[key]
    
    def is_full(self) -> bool:
        return len(self._data) >= self.max_size
    
    def flush(self) -> List[Tuple[str, Any]]:
        items = list(self._data.items())
        self._data.clear()
        return sorted(items, key=lambda x: x[0])
    
    def get_all(self) -> List[Tuple[str, Any]]:
        return sorted(self._data.items(), key=lambda x: x[0])


class SSTable:
    def __init__(self, data: List[Tuple[str, Any]]):
        self._data = dict(data)
        self._sorted_keys = sorted(self._data.keys())
    
    def get(self, key: str) -> Optional[Any]:
        return self._data.get(key)
    
    def get_all(self) -> List[Tuple[str, Any]]:
        return [(k, self._data[k]) for k in self._sorted_keys]
    
    def size(self) -> int:
        return len(self._data)
    
    def merge(self, other: 'SSTable') -> 'SSTable':
        merged_data = {}
        all_keys = sorted(set(self._sorted_keys + other._sorted_keys))
        for key in all_keys:
            if key in other._data:
                merged_data[key] = other._data[key]
            elif key in self._data:
                merged_data[key] = self._data[key]
        return SSTable(list(merged_data.items()))


class Transaction:
    def __init__(self, store: 'KeyValueStore', tx_id: str):
        self.store = store
        self.tx_id = tx_id
        self._writes: Dict[str, Any] = {}
        self._deletes: set = set()
        self._snapshot: Dict[str, Any] = {}
        self._committed = False
        self._rolled_back = False
        self._create_snapshot()
    
    def _create_snapshot(self) -> None:
        for k, v in self.store.memtable.get_all():
            if v is not self.store._tombstone:
                self._snapshot[k] = v
        
        for level in self.store.levels:
            for sstable in reversed(level):
                for k, v in sstable.get_all():
                    if v is not self.store._tombstone and k not in self._snapshot:
                        self._snapshot[k] = v
    
    def get(self, key: str) -> Optional[Any]:
        if self._committed or self._rolled_back:
            raise RuntimeError("Transaction is already committed or rolled back")
        
        if key in self._deletes:
            return None
        
        if key in self._writes:
            value = self._writes[key]
            if value is self.store._tombstone:
                return None
            return value
        
        return self._snapshot.get(key)
    
    def put(self, key: str, value: Any) -> None:
        if self._committed or self._rolled_back:
            raise RuntimeError("Transaction is already committed or rolled back")
        
        self._writes[key] = value
        if key in self._deletes:
            self._deletes.remove(key)
    
    def delete(self, key: str) -> bool:
        if self._committed or self._rolled_back:
            raise RuntimeError("Transaction is already committed or rolled back")
        
        if self.get(key) is None:
            return False
        
        self._writes[key] = self.store._tombstone
        self._deletes.add(key)
        return True
    
    def exists(self, key: str) -> bool:
        return self.get(key) is not None
    
    def commit(self) -> None:
        if self._committed:
            return
        if self._rolled_back:
            raise RuntimeError("Cannot commit a rolled back transaction")
        
        if self.store.wal:
            self.store.wal.write_transaction_begin(self.tx_id)
        
        for key, value in self._writes.items():
            if self.store.wal:
                if value is self.store._tombstone:
                    self.store.wal.write_delete(key)
                else:
                    self.store.wal.write_put(key, value)
            self.store.memtable.put(key, value)
        
        if self.store.wal:
            self.store.wal.write_transaction_commit(self.tx_id)
        
        if self.store.memtable.is_full():
            self.store._flush_memtable()
        
        self._committed = True
    
    def rollback(self) -> None:
        if self._rolled_back:
            return
        if self._committed:
            raise RuntimeError("Cannot rollback a committed transaction")
        
        if self.store.wal:
            self.store.wal.write_transaction_rollback(self.tx_id)
        
        self._rolled_back = True
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if not self._committed and not self._rolled_back:
            self.rollback()


class KeyValueStore:
    def __init__(self, memtable_size: int = 1000, level_size_multiplier: int = 10, wal_file: Optional[str] = "wal.log"):
        self.memtable = MemTable(memtable_size)
        self.levels: List[List[SSTable]] = []
        self.level_size_multiplier = level_size_multiplier
        self._tombstone = object()
        self.wal = WriteAheadLog(wal_file) if wal_file else None
        self._tx_counter = 0
        self._lock = threading.Lock()
        
        if self.wal:
            self.wal.replay(self)
    
    def begin_transaction(self) -> Transaction:
        with self._lock:
            self._tx_counter += 1
            tx_id = f"tx_{self._tx_counter}"
        return Transaction(self, tx_id)
    
    def put(self, key: str, value: Any) -> None:
        if self.wal:
            self.wal.write_put(key, value)
        self.memtable.put(key, value)
        if self.memtable.is_full():
            self._flush_memtable()
    
    def get(self, key: str) -> Optional[Any]:
        value = self.memtable.get(key)
        if value is not None:
            if value is self._tombstone:
                return None
            return value
        
        for level in self.levels:
            for sstable in reversed(level):
                value = sstable.get(key)
                if value is not None:
                    if value is self._tombstone:
                        return None
                    return value
        
        return None
    
    def delete(self, key: str) -> bool:
        if self.get(key) is None:
            return False
        if self.wal:
            self.wal.write_delete(key)
        self.memtable.put(key, self._tombstone)
        if self.memtable.is_full():
            self._flush_memtable()
        return True
    
    def exists(self, key: str) -> bool:
        return self.get(key) is not None
    
    def clear(self) -> None:
        self.memtable = MemTable(self.memtable.max_size)
        self.levels = []
        if self.wal:
            self.wal.clear()
    
    def size(self) -> int:
        count = len([k for k, v in self.memtable.get_all() if v is not self._tombstone])
        for level in self.levels:
            for sstable in level:
                count += len([k for k, v in sstable.get_all() if v is not self._tombstone])
        return count
    
    def keys(self):
        all_keys = set()
        for k, v in self.memtable.get_all():
            if v is not self._tombstone:
                all_keys.add(k)
        for level in self.levels:
            for sstable in level:
                for k, v in sstable.get_all():
                    if v is not self._tombstone:
                        all_keys.add(k)
        return all_keys
    
    def _flush_memtable(self) -> None:
        if not self.memtable._data:
            return
        
        data = self.memtable.flush()
        new_sstable = SSTable(data)
        
        if self.wal:
            self.wal.clear()
        
        level = 0
        while True:
            if level >= len(self.levels):
                self.levels.append([])
            
            self.levels[level].append(new_sstable)
            
            max_tables = self.level_size_multiplier ** level
            if len(self.levels[level]) <= max_tables:
                break
            
            tables_to_merge = self.levels[level]
            self.levels[level] = []
            
            merged = tables_to_merge[0]
            for table in tables_to_merge[1:]:
                merged = merged.merge(table)
            
            new_sstable = merged
            level += 1
    
    def _compact_level(self, level: int) -> None:
        if level >= len(self.levels) or len(self.levels[level]) <= 1:
            return
        
        tables = self.levels[level]
        self.levels[level] = []
        
        merged = tables[0]
        for table in tables[1:]:
            merged = merged.merge(table)
        
        if level + 1 >= len(self.levels):
            self.levels.append([])
        
        self.levels[level + 1].append(merged)
        
        max_tables = self.level_size_multiplier ** (level + 1)
        if len(self.levels[level + 1]) > max_tables:
            self._compact_level(level + 1)


if __name__ == "__main__":
    kv = KeyValueStore(memtable_size=5)
    
    kv.put("name", "Alice")
    kv.put("age", 30)
    kv.put("city", "New York")
    kv.put("country", "USA")
    kv.put("zip", "10001")
    kv.put("phone", "555-1234")
    
    print(f"Name: {kv.get('name')}")
    print(f"Age: {kv.get('age')}")
    print(f"City: {kv.get('city')}")
    print(f"Store size: {kv.size()}")
    
    print(f"Has 'name': {kv.exists('name')}")
    print(f"Has 'email': {kv.exists('email')}")
    
    kv.delete("city")
    print(f"After deleting 'city', size: {kv.size()}")
    print(f"Get 'city': {kv.get('city')}")
    
    print("\n--- Transaction Example ---")
    with kv.begin_transaction() as tx:
        tx.put("account1", 100)
        tx.put("account2", 200)
        print(f"Account1 in tx: {tx.get('account1')}")
        print(f"Account2 in tx: {tx.get('account2')}")
        print(f"Account1 in store (before commit): {kv.get('account1')}")
        tx.commit()
    
    print(f"Account1 in store (after commit): {kv.get('account1')}")
    print(f"Account2 in store (after commit): {kv.get('account2')}")
    
    print("\n--- Transaction Rollback Example ---")
    tx2 = kv.begin_transaction()
    tx2.put("temp1", "value1")
    tx2.put("temp2", "value2")
    print(f"Temp1 in tx: {tx2.get('temp1')}")
    tx2.rollback()
    print(f"Temp1 in store (after rollback): {kv.get('temp1')}")
