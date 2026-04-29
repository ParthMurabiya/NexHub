import os

import requests

def search_product_rapidapi(query):

    url = "https://real-time-product-search.p.rapidapi.com/search"

    headers = {
         "X-RapidAPI-Key": os.getenv("RAPIDAPI_KEY"), # 🔥 replace
        "X-RapidAPI-Host": "real-time-product-search.p.rapidapi.com"
    }

    params = {
        "q": query,
        "country": "in",
        "language": "en"
    }

    response = requests.get(url, headers=headers, params=params)

    data = response.json()

    if "data" in data and len(data["data"]) > 0:
        product = data["data"][0]

        return {
            "title": product.get("product_title"),
            "brand": product.get("product_brand"),
            "price": product.get("product_price"),
        }

    return None