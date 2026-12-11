import requests
r = requests.get("http://127.0.0.1:8000/health")
print(r.status_code, r.json())

r2 = requests.get("http://127.0.0.1:8000/")
print(r2.status_code, r2.json())