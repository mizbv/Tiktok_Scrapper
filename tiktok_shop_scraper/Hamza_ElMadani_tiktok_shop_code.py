import time
import json
import pandas as pd
from playwright.sync_api import sync_playwright

OUT_CSV = "tiktok_reviews.csv"
SHOP_URL = "https://www.tiktok.com/@lancome.official/shop"
TARGET_REGIONS = {"SA", "VN", "Saudi Arabia", "Vietnam"}

def scrape_reviews():
    reviews = []
    xhr_urls = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(locale="en-US")
        page = context.new_page()

        # Step 1: Go to shop and collect product URLs
        print("🔎 Opening Lancome Official Shop...")
        page.goto(SHOP_URL, timeout=60000)
        time.sleep(8)

        product_links = []
        for link in page.locator("a").all():
            href = link.get_attribute("href")
            if href and "/product/" in href:
                if not href.startswith("http"):
                    href = "https://www.tiktok.com" + href
                product_links.append(href)
        product_links = list(dict.fromkeys(product_links))  # remove duplicates
        print(f"Found {len(product_links)} products.")

        # Step 2: Visit each product and extract reviews
        for prod_url in product_links[:10]:  # limit to first 10 for speed
            print(f"Visiting product: {prod_url}")
            page.goto(prod_url, timeout=60000)
            time.sleep(6)

            # Try to click "Ratings" or "Reviews" tab
            try:
                page.click('text=Ratings')
                print("Clicked Ratings tab.")
                time.sleep(3)
            except Exception:
                try:
                    page.click('text=Reviews')
                    print("Clicked Reviews tab.")
                    time.sleep(3)
                except Exception:
                    print("No Ratings/Reviews tab found.")

            # Listen for XHR review responses
            def handle_response(response):
                url = response.url
                if response.request.resource_type == "xhr":
                    xhr_urls.add(url)
                    with open("xhr_urls.txt", "w", encoding="utf-8") as f:
                        f.write("\n".join(xhr_urls))
                if "review" in url or "comment" in url or "rating" in url:
                    try:
                        data = response.json()
                        items = data.get("data", {}).get("reviews", []) or data.get("reviews", []) or data.get("items", [])
                        for r in items:
                            region = (
                                r.get("region") or
                                r.get("country") or
                                r.get("user", {}).get("region") or
                                r.get("user", {}).get("country")
                            )
                            if region and any(t in str(region) for t in TARGET_REGIONS):
                                reviews.append({
                                    "region": region,
                                    "review": r.get("comment") or r.get("content") or r.get("review_text"),
                                    "rating": r.get("rating") or r.get("score"),
                                    "user": r.get("user", {}).get("nickname") or r.get("user_name") or r.get("author"),
                                    "date": r.get("create_time") or r.get("date"),
                                    "product_url": prod_url
                                })
                                print("✅ Review:", r.get("comment") or r.get("content") or r.get("review_text"))
                    except Exception as e:
                        print("Error parsing review JSON:", e)

            page.on("response", handle_response)

            # Scroll to load more reviews
            for _ in range(8):
                page.mouse.wheel(0, 2000)
                time.sleep(1)

        browser.close()
    return reviews

def main():
    all_reviews = scrape_reviews()
    if all_reviews:
        df = pd.DataFrame(all_reviews)
        df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
        print(f"✅ Saved {len(all_reviews)} reviews to {OUT_CSV}")
    else:
        print("⚠️ Still no reviews found. Check xhr_urls.txt and the debug output above for review endpoints and update your filter/logic.")

if __name__ == "__main__":
    main()