from playwright.sync_api import sync_playwright, expect

with sync_playwright() as engine:
    browser = engine.chromium.launch()
    for width in (390, 1360):
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.goto("http://127.0.0.1:8000")
        expect(page.locator("h2")).to_have_text("Left flaperon")
        page.select_option("#compare", "A")
        expect(page.get_by_text("Compared with revision A")).to_be_visible()
        page.fill("#query", "flaperon")
        page.press("#query", "Enter")
        page.get_by_role("button", name="Right flaperon", exact=False).click()
        expect(page.locator("h2")).to_have_text("Right flaperon")
        page.locator("summary").last.click()
        expect(page.locator("details").last.locator("img")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.set_input_files("#file", "example.png")
        expect(page.locator("h2")).to_have_text("Left flaperon", timeout=15000)
        page.close()
    browser.close()
