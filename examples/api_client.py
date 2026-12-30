"""Test the running API like another program would. Start the server first, then: uv run -m examples.api_client"""
import time

import httpx

api = httpx.Client(base_url="http://localhost:8000", timeout=180, trust_env=False)


def headers(name: str) -> dict:
    return {"Authorization": "Bearer " + api.post("/login", json={"name": name, "password": "demo"}).json()["token"]}


anna, bram = headers("anna"), headers("bram")
print("no token           ->", api.post("/conversations").status_code)
print("wrong password     ->", api.post("/login", json={"name": "anna", "password": "x"}).status_code)
print("anna sees approvals->", api.get("/approvals", headers=anna).status_code)
cid = api.post("/conversations", headers=anna).json()["id"]
print("empty message      ->", api.post(f"/conversations/{cid}/messages", headers=anna, json={"text": ""}).status_code)
print("bram reads anna's chat ->", api.get(f"/conversations/{cid}/messages", headers=bram).status_code)

print("\nevents arrive one by one:")
start = time.perf_counter()
with api.stream("POST", f"/conversations/{cid}/messages", headers=anna, json={"text": "Where is order 1004?"}) as response:
    for line in response.iter_lines():
        if line:
            print(f"  {time.perf_counter() - start:5.1f}s {line[:160]}")
