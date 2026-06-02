from playwright.sync_api import sync_playwright

HOUSE_GUID = "0191c5ff-97d5-7148-9000-52e32016d1b0"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    api_responses = []


    def handle_response(response):
        if "passports/search" in response.url:
            try:
                api_responses.append(response.json())
            except:
                pass


    page.on("response", handle_response)

    url = f"https://dom.gosuslugi.ru/#!/passport/show?houseGuid={HOUSE_GUID}&houseTypeCode=1"
    page.goto(url, wait_until="networkidle")
    page.wait_for_timeout(3000)

    browser.close()

    if api_responses:
        print("\nЭлектронный паспорт многоквартирного дома:\n")
        for param in api_responses[0].get("parameters", []):
            print(f"{param.get('paramCode'):10} -> {param.get('name'):30} -> {param.get('value')}")