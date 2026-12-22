"""Turn an infographic design into a PNG with a headless browser."""
from .templates import FIT, STYLES, build_html


def render_post(style: str, words: dict, brand: str, domain: str, out_path: str, size: int = 1080) -> str:
    try:
        from playwright.sync_api import sync_playwright  # needs Chromium, which the web host doesn't have
    except ImportError:
        raise ValueError("Instagram images can't be made online yet. Use the dashboard on your computer for these") from None
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": size, "height": size})
            page.set_content(build_html(style, words, brand, domain), wait_until="networkidle")
            loaded = page.evaluate(
                "async () => { await document.fonts.ready; return [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replaceAll('\"', '')) }")
            missing = set(STYLES[style]["fonts"]) - set(loaded)
            if missing:
                raise ValueError(f"Couldn't load the fonts for this design ({', '.join(sorted(missing))}). Check the internet connection")
            if not page.evaluate(FIT):
                raise ValueError("The text is too long for this design")
            page.screenshot(path=out_path, clip={"x": 0, "y": 0, "width": size, "height": size})
        finally:
            browser.close()
    return out_path
