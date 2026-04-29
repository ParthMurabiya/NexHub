import os

import requests

API_URL = "https://api-inference.huggingface.co/models/facebook/bart-large-mnli"
HEADERS = {
    "Authorization": f"Bearer {os.getenv('HUGGINGFACE_API_KEY')}"
}

def classify_product(text):
    labels = [
        "mobile phone",
        "laptop",
        "headphones",
        "smartwatch",
        "camera",
        "tablet"
    ]

    payload = {
        "inputs": text,
        "parameters": {"candidate_labels": labels}
    }

    response = requests.post(API_URL, headers=HEADERS, json=payload)
    return response.json()

import re

def extract_electronics_data(text):
    text_lower = text.lower()

    data = {
        "title": text,
        "brand": None,
        "color": None,
        "storage": None,
        "ram": None,
    }

    # BRAND DETECTION
    brands = ["apple", "samsung", "sony", "hp", "dell", "lenovo", "asus", "mi", "realme", "oneplus"]
    for b in brands:
        if b in text_lower:
            data["brand"] = b.capitalize()

    # COLOR
    colors = ["black", "white", "blue", "red", "silver"]
    for c in colors:
        if c in text_lower:
            data["color"] = c

    # STORAGE (128GB etc.)
    storage = re.findall(r'(\d+)\s?gb(?!\s?ram)', text_lower)
    if storage:
        data["storage"] = storage[0] + "GB"

    # RAM
    ram = re.findall(r'(\d+)\s?gb\s?ram', text_lower)
    if ram:
        data["ram"] = ram[0] + "GB"

    return data