import requests

invoke_url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.2-klein-4b"

headers = {
    "Authorization": "Bearer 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",
    "Accept": "application/json",
}

payload = {
    "prompt": "a simple red apple",
    "width": 1024,
    "height": 1024,
    "seed": 0,
    "steps": 4
}

response = requests.post(invoke_url, headers=headers, json=payload)
response.raise_for_status()
print(response.json().keys())
if 'data' in response.json():
    print(response.json()['data'][0].keys())
elif 'artifacts' in response.json():
    print(response.json()['artifacts'][0].keys())
