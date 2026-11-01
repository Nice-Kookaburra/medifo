import requests

urls = {
    "NIH API": "https://ods.od.nih.gov/api/",
    "Magnesium": "https://ods.od.nih.gov/factsheets/Magnesium-Consumer/"
}

print("Starting NIH connection test...", flush=True)

for name, url in urls.items():
    try:
        response = requests.get(url, timeout=20)
        print(f"{name}: HTTP {response.status_code}", flush=True)

    except requests.RequestException as e:
        print(f"{name}: ERROR - {e}", flush=True)

print("Test completed.", flush=True)