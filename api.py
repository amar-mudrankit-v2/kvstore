from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Any, List, Dict
from lsm_tree import KeyValueStore

app = FastAPI()
kv_store = KeyValueStore()


class KeyValueRequest(BaseModel):
    value: Any


class KeyValueResponse(BaseModel):
    key: str
    value: Any


class DeleteResponse(BaseModel):
    key: str
    deleted: bool


class ExistsResponse(BaseModel):
    key: str
    exists: bool


class SizeResponse(BaseModel):
    size: int


class TransactionOperation(BaseModel):
    op: str
    key: str
    value: Optional[Any] = None


class TransactionRequest(BaseModel):
    operations: List[TransactionOperation]


class TransactionResponse(BaseModel):
    success: bool
    results: List[Dict[str, Any]]


@app.get("/")
def root():
    return {"message": "Key-Value Store API"}


@app.put("/keys/{key}")
def put_key(key: str, request: KeyValueRequest):
    kv_store.put(key, request.value)
    return {"key": key, "value": request.value}


@app.get("/keys/{key}")
def get_key(key: str):
    value = kv_store.get(key)
    if value is None:
        raise HTTPException(status_code=404, detail=f"Key '{key}' not found")
    return {"key": key, "value": value}


@app.delete("/keys/{key}")
def delete_key(key: str):
    deleted = kv_store.delete(key)
    return {"key": key, "deleted": deleted}


@app.get("/keys/{key}/exists")
def key_exists(key: str):
    exists = kv_store.exists(key)
    return {"key": key, "exists": exists}


@app.post("/clear")
def clear_store():
    kv_store.clear()
    return {"message": "Store cleared"}


@app.get("/size")
def get_size():
    return {"size": kv_store.size()}


@app.get("/keys")
def list_keys():
    keys = list(kv_store.keys())
    return {"keys": keys}


@app.post("/transaction")
def execute_transaction(request: TransactionRequest):
    tx = kv_store.begin_transaction()
    results = []
    
    try:
        for op in request.operations:
            if op.op == "GET":
                value = tx.get(op.key)
                results.append({"op": "GET", "key": op.key, "value": value, "found": value is not None})
            elif op.op == "PUT":
                if op.value is None:
                    raise HTTPException(status_code=400, detail=f"PUT operation requires a value for key '{op.key}'")
                tx.put(op.key, op.value)
                results.append({"op": "PUT", "key": op.key, "value": op.value})
            elif op.op == "DELETE":
                deleted = tx.delete(op.key)
                results.append({"op": "DELETE", "key": op.key, "deleted": deleted})
            elif op.op == "EXISTS":
                exists = tx.exists(op.key)
                results.append({"op": "EXISTS", "key": op.key, "exists": exists})
            else:
                raise HTTPException(status_code=400, detail=f"Unknown operation: {op.op}")
        
        tx.commit()
        return {"success": True, "results": results}
    except Exception as e:
        tx.rollback()
        raise HTTPException(status_code=500, detail=str(e))

