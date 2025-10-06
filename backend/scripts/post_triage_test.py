import requests

url='http://127.0.0.1:8000/api/triage'
payload={
    "tenant_message": "There is a leak under my sink and water is pooling.",
    "tenant_id": "t-1",
    "property_id": "p-1",
    "unit": "101",
    "geolocation": {"lat": 37.7749, "lng": -122.4194},
}
print('Posting to',url)
r=requests.post(url,json=payload)
print('Status',r.status_code)
try:
    print(r.json())
except Exception as e:
    print('Non-json response:', r.text)
