import os
import re
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

st.set_page_config(layout="centered", page_title="Price Compare",
                   page_icon="🔎", initial_sidebar_state="expanded")


def get_api_key():
    """Key code mein nahi, .streamlit/secrets.toml ya environment mein rakhein."""
    try:
        key = st.secrets["SERPAPI_KEY"]
    except Exception:
        key = os.getenv("SERPAPI_KEY", "")
    return str(key).strip()


def parse_price(item):
    """SerpAPI ka extracted_price use karta hai; '₹1,299.00' jaisi string bhi chalegi."""
    if item.get("extracted_price") is not None:
        return float(item["extracted_price"])
    digits = re.sub(r"[^\d.]", "", str(item.get("price", "")))
    return float(digits) if digits else None


@st.cache_data(ttl=3600, show_spinner=False)
def search_products(name, api_key):
    """Ek hi naam ki dobara search par API credit kharch nahi hota (1 ghanta)."""
    response = requests.get(
        "https://serpapi.com/search.json",
        params={"engine": "google_shopping", "q": name, "gl": "in",
                "hl": "en", "api_key": api_key},
        timeout=20,
    )
    data = response.json()
    if response.status_code != 200 or "error" in data:
        raise RuntimeError(data.get("error", f"HTTP {response.status_code}"))

    products = []
    for item in data.get("shopping_results", []):
        price = parse_price(item)
        if price is None:
            continue  # bina price wali listing compare nahi hoti
        products.append({
            "source": item.get("source", "Unknown"),
            "title": item.get("title", ""),
            "price": price,
            "price_text": item.get("price", f"₹{price:,.2f}"),
            "link": item.get("product_link") or item.get("link"),
            "thumbnail": item.get("thumbnail"),
        })
    return sorted(products, key=lambda p: p["price"])  # sabse sasta pehle


# ---------------- Header ----------------
logo = Path(__file__).with_name("e_pharmacy.png")
left, right = st.columns([1, 3])
if logo.exists():
    left.image(str(logo), width=150)
right.header("E-Pharmacy Price Comparison")

# ---------------- Sidebar ----------------
with st.sidebar.form("search"):
    st.title("Medicine ka naam")
    medicine = st.text_input("Naam yahan likhiye 👇", placeholder="e.g. Dolo 650")
    count = st.slider("Kitne options dekhne hain?", 1, 10, 5)
    submitted = st.form_submit_button("Compare karein")

if not submitted:
    st.info("Left side mein medicine ka naam likhkar **Compare karein** dabaiye.")
    st.stop()

api_key = get_api_key()
if not api_key:
    st.error("SERPAPI_KEY nahi mili. `.streamlit/secrets.toml` mein key daaliye.")
    st.stop()
if not medicine.strip():
    st.warning("Pehle medicine ka naam likhiye.")
    st.stop()

try:
    with st.spinner("Prices dhundh rahe hain..."):
        products = search_products(medicine.strip(), api_key)[:count]
except (requests.RequestException, RuntimeError) as error:
    st.error(f"Search nahi ho paya: {error}")
    st.stop()

if not products:
    st.warning("Is naam se koi price nahi mili. Spelling check kijiye.")
    st.stop()

# ---------------- Best option ----------------
best, worst = products[0], products[-1]
st.title("Best Option")
with st.container(border=True):
    pic, info = st.columns([1, 3])
    if best["thumbnail"]:
        pic.image(best["thumbnail"])
    info.subheader(best["source"])
    info.write(best["title"][:80])
    info.metric("Price", best["price_text"],
                delta=f"₹{worst['price'] - best['price']:,.2f} sabse mehenge se kam"
                if len(products) > 1 else None, delta_color="off")
    if best["link"]:
        info.link_button("Buy karein", best["link"])

# ---------------- All options ----------------
st.title("Saare Options")
for rank, product in enumerate(products, start=1):
    with st.container(border=True):
        a, b = st.columns([3, 1])
        a.markdown(f"**{rank}. {product['source']}**")
        a.caption(product["title"][:80])
        b.write(product["price_text"])
        if product["link"]:
            b.link_button("Buy", product["link"])

# ---------------- Chart ----------------
st.title("Price Chart")
chart = pd.DataFrame(
    {"Price (₹)": [p["price"] for p in products]},
    index=[f"{i}. {p['source']}" for i, p in enumerate(products, 1)],
)
st.bar_chart(chart)

st.caption("Prices Google Shopping se aati hain aur badal sakti hain. Kharidne se pehle "
           "seller ki site par price aur medicine ki details check kijiye. "
           "Prescription wali dawa doctor ki salah se hi lein.")