"""Instagram infographic designs (1080x1080). The AI writes only the words; these decide how they look.

The styles come from the retro-site-infographic skill. Every design uses the same HTML, so any post can be
switched to another design without asking the AI again. 1rem = 10px, and FIT shrinks it when the text is long.
"""
import random
from html import escape

# 24x24 line icons the AI can pick for each step
ICONS = {
    "camera": '<path d="M3 8h4l2-3h6l2 3h4v11H3z"/><circle cx="12" cy="13" r="3.5"/>',
    "tag": '<path d="M3 12V3h9l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.3"/>',
    "share": '<circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="5.5" r="2.6"/><circle cx="18" cy="18.5" r="2.6"/><path d="M8.3 10.8l7.4-4M8.3 13.2l7.4 4"/>',
    "chat": '<path d="M3 4h18v13h-9l-5 4v-4H3z"/><path d="M8 9h8M8 12.5h5"/>',
    "heart": '<path d="M12 20.5C5 15.5 3 12 3 8.8A4.6 4.6 0 0 1 12 7a4.6 4.6 0 0 1 9 1.8c0 3.2-2 6.700-9 11.700z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 6.500V12l4 2.500"/>',
    "search": '<circle cx="10.500" cy="10.500" r="6.500"/><path d="M15.500 15.500L21 21"/>',
    "shop": '<path d="M4 10v10h16V10M3 9l2-5h14l2 5a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0zM10 20v-5h4v5"/>',
    "phone": '<rect x="6.500" y="2.500" width="11" height="19" rx="2.500"/><path d="M11 18.500h2"/>',
    "star": '<path d="M12 3l2.700 5.800 6.300.8-4.600 4.300 1.200 6.300L12 17.100l-5.600 3.100 1.200-6.300L3 9.600l6.300-.8z"/>',
    "gift": '<path d="M4 11h16v10H4zM3 7h18v4H3zM12 7v14M12 7C9 7 7 6 7 4.500S10.500 2.500 12 7c1.500-4.500 5-4 5-2.500S15 7 12 7z"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.700 0l3.500-3.500a4 4 0 0 0-5.700-5.700L12 6.300M14 10a4 4 0 0 0-5.700 0l-3.500 3.500a4 4 0 0 0 5.700 5.700l1.500-1.500"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M7.500 12.500l3 3 6-6.500"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    "grid": '<rect x="3.500" y="3.500" width="7" height="7"/><rect x="13.500" y="3.500" width="7" height="7"/><rect x="3.500" y="13.500" width="7" height="7"/><rect x="13.500" y="13.500" width="7" height="7"/>',
    "people": '<circle cx="8.500" cy="8" r="3.500"/><path d="M2 20c0-4 3-6.500 6.500-6.500S15 16 15 20M15.500 4.800a3.500 3.500 0 0 1 0 6.400M17.500 14c2.700.7 4.500 3 4.500 6"/>',
}

BASE = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1080px; overflow: hidden; }
main { position: relative; width: 1080px; height: 1080px; overflow: hidden; display: flex; flex-direction: column; gap: 3.400rem; padding: 64px 68px 48px; isolation: isolate; }
.art { position: absolute; inset: 0; z-index: -1; } .art svg { display: block; width: 1080px; height: 1080px; }
h1 { font-size: 8.400rem; line-height: 1.04; text-wrap: balance; }
h1 em { font-style: normal; } h1 em.keep { white-space: nowrap; }
.why { font-size: 3.400rem; line-height: 1.32; margin-top: 2.200rem; text-wrap: pretty; }
.steps { flex: 1; min-height: 0; list-style: none; display: grid; grid-auto-rows: 1fr; gap: 2rem; }
.steps li { position: relative; min-height: 0; min-width: 0; display: flex; align-items: center; gap: 2.600rem; padding: 1.600rem 2.800rem; }
.steps b { flex: none; display: grid; place-items: center; width: 7.600rem; height: 7.600rem; font-size: 4.200rem; line-height: 1; }
.steps div { flex: 1; min-width: 0; }
.steps strong { display: block; font-size: 3.700rem; line-height: 1.12; }
.steps span { display: block; font-size: 2.800rem; line-height: 1.28; margin-top: .5rem; }
.steps i { flex: none; } .steps svg { display: block; width: 7rem; height: 7rem; fill: none; stroke: currentColor; stroke-width: 1.700; stroke-linecap: round; stroke-linejoin: round; }
.cols .steps { grid-template-columns: repeat(3, 1fr); }
.cols .steps li { flex-direction: column; justify-content: center; text-align: center; padding: 2.200rem 1.800rem; gap: 1.600rem; }
.cols .steps div { flex: none; width: 100%; }
.cols .steps strong { font-size: 3.400rem; } .cols .steps svg { width: 9rem; height: 9rem; }
footer { display: flex; align-items: center; justify-content: space-between; gap: 30px; font-size: 27px; line-height: 1.2; }
footer strong { display: block; font-size: 33px; }
footer div { flex: none; } footer p { font-size: 31px; font-weight: 700; text-align: right; }
"""


def _rays(cx, cy, n, color):
    """Sunburst wedges around a point."""
    import math
    out = []
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + .5) / n
        out.append(f"M{cx} {cy}L{cx + 1700 * math.cos(a):.0f} {cy + 1700 * math.sin(a):.0f}L{cx + 1700 * math.cos(b):.0f} {cy + 1700 * math.sin(b):.0f}z")
    return f'<path d="{"".join(out)}" fill="{color}"/>'


def _cloud(x, y, s, fill="#fff", o=1):
    return (f'<g transform="translate({x} {y}) scale({s})" fill="{fill}" opacity="{o}"><circle cx="60" cy="70" r="50"/><circle cx="130" cy="45" r="65"/>'
            f'<circle cx="205" cy="70" r="52"/><rect x="20" y="65" width="225" height="57" rx="28"/></g>')


STYLES = {
    "retro": {
        "name": "Retro 70s", "fonts": {"Shrikhand": "", "Space Grotesk": ":wght@500;700"}, "layout": "",
        "css": """
main { background: #FFF4E0; color: #1A1423; font-family: "Space Grotesk"; font-weight: 500; }
h1 { font-family: Shrikhand; font-weight: 400; color: #D7263D; text-shadow: 4px 4px 0 #F4B942; }
h1 em { color: #14796D; }
.steps li { background: #FFFDF7; border: 4px solid #1A1423; border-radius: 22px; box-shadow: 8px 8px 0 #1A1423; }
.steps b { font-family: Shrikhand; font-weight: 400; border-radius: 50%; border: 4px solid #1A1423; background: #F4B942; }
.steps li:nth-child(2) b { background: #F08A54; } .steps li:nth-child(3) b { background: #5CC0B4; }
footer { background: #1A1423; color: #FFF4E0; margin: 10px -68px -48px; padding: 26px 68px 30px; }
footer strong { font-family: Shrikhand; font-weight: 400; color: #F4B942; }""",
        "art": _rays(540, 1080, 24, "#FBE3B5"),
    },
    "pink": {
        "name": "Pink pastel", "fonts": {"Fredoka": ":wght@500;600", "Quicksand": ":wght@600;700"}, "layout": "cols",
        "css": """
main { background: #FFE5EC; color: #3D1A3A; font-family: Quicksand; font-weight: 600; text-align: center; }
header { padding: 0 54px; }
h1 { font-family: Fredoka; font-weight: 600; }
h1 em { color: #C9285A; }
.steps li { background: #fff; border-radius: 48px; box-shadow: 0 14px 34px rgb(201 40 90 / .16); }
.steps b { font-family: Fredoka; font-weight: 600; border-radius: 50%; background: #C9285A; color: #fff; border: 6px solid #FFD3DF; }
.steps li:nth-child(2) b { background: #7B4FA3; border-color: #E6D8F1; }
.steps strong { font-family: Fredoka; font-weight: 600; } .steps svg { color: #C9285A; } .steps li:nth-child(2) svg { color: #7B4FA3; }
footer { text-align: left; background: #3D1A3A; color: #fff; border-radius: 60px; padding: 20px 44px; }
footer strong { font-family: Fredoka; font-weight: 600; color: #FFB3C6; }""",
        "art": '<circle cx="60" cy="90" r="190" fill="#FFCFDB"/><circle cx="1050" cy="330" r="160" fill="#E6D8F1"/><circle cx="70" cy="930" r="220" fill="#E6D8F1"/><circle cx="1010" cy="960" r="230" fill="#FFCFDB"/>'
               '<path d="M1010 40q8 34 42 42q-34 8-42 42q-8-34-42-42q34-8 42-42zM52 52q6 24 30 30q-24 6-30 30q-6-24-30-30q24-6 30-30z" fill="#FB6F92"/>',
    },
    "ocean": {
        "name": "Ocean blue", "fonts": {"Poppins": ":wght@600;700", "Nunito": ":wght@600;700"}, "layout": "",
        "css": """
main { background: linear-gradient(#0B2545, #134074 60%, #1B6CA8); color: #F8FBFF; font-family: Nunito; font-weight: 600; }
h1 { font-family: Poppins; font-weight: 700; letter-spacing: -.02em; }
h1 em { color: #6FD8F7; }
.steps li { background: #F8FBFF; color: #0B2545; border-radius: 30px; box-shadow: 0 14px 30px rgb(4 16 35 / .3); }
.steps b { font-family: Poppins; font-weight: 700; background: #13315C; color: #fff; border-radius: 24px; }
.steps strong { font-family: Poppins; font-weight: 600; } .steps svg { color: #1B6CA8; }
footer strong { font-family: Poppins; font-weight: 700; }""",
        "art": '<path d="M0 640Q180 560 360 640T720 640T1080 640V1080H0z" fill="#1B6CA8" opacity=".45"/><path d="M0 800Q180 730 360 800T720 800T1080 800V1080H0z" fill="#2487C4" opacity=".4"/><path d="M0 965Q180 915 360 965T720 965T1080 965V1080H0z" fill="#0B2545"/>'
               '<g fill="none" stroke="#6FD8F7" stroke-width="4" opacity=".55"><circle cx="1044" cy="36" r="26"/><circle cx="1050" cy="96" r="12"/><circle cx="992" cy="28" r="10"/></g>',
    },
    "cartoon": {
        "name": "Cartoon", "fonts": {"Bangers": "", "Comic Neue": ":wght@700"}, "layout": "cols",
        "css": """
main { background: #FFE45E; color: #111; font-family: "Comic Neue"; font-weight: 700; }
h1 { font-family: Bangers; font-weight: 400; font-size: 10.200rem; letter-spacing: .02em; line-height: 1; }
h1 em { color: #D62828; }
.why { background: #fff; border: 5px solid #111; border-radius: 34px; padding: 1.800rem 2.800rem; position: relative; width: fit-content; }
.why::after { content: ""; position: absolute; left: 70px; bottom: -27px; width: 40px; height: 40px; background: #fff; border: solid #111; border-width: 0 5px 5px 0; transform: skewY(40deg) rotate(8deg); }
.steps { margin-top: 1rem; }
.steps li { background: #fff; border: 6px solid #111; position: relative; }
.steps li:nth-child(1) { background: #BFE7F7; } .steps li:nth-child(3) { background: #FFC9C9; }
.steps b { font-family: Bangers; font-weight: 400; font-size: 5rem; background: #D62828; color: #fff; border: 5px solid #111; transform: rotate(-6deg); }
.steps strong { font-family: Bangers; font-weight: 400; font-size: 4.200rem !important; letter-spacing: .02em; }
footer { background: #111; color: #fff; margin: 6px -68px -48px; padding: 24px 68px 28px; }
footer strong { font-family: Bangers; font-weight: 400; font-size: 40px; letter-spacing: .03em; color: #FFE45E; }""",
        "art": '<defs><pattern id="d" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="13" cy="13" r="6" fill="#FFC93C"/></pattern></defs><path d="M560 0H1080V620z" fill="url(#d)"/><path d="M0 560V1080H620z" fill="url(#d)"/>',
    },
    "cloudy": {
        "name": "Cloudy sky", "fonts": {"Comfortaa": ":wght@700", "Nunito": ":wght@600;800"}, "layout": "",
        "css": """
main { background: linear-gradient(#8FD0F0, #E6F6FF 75%); color: #1E3A5F; font-family: Nunito; font-weight: 600; text-align: center; }
h1 { font-family: Comfortaa; font-weight: 700; font-size: 7.600rem; line-height: 1.12; }
h1 em { color: #0A5A94; }
.steps li { background: #fff; border-radius: 90px; padding-inline: 3.200rem 4.400rem; box-shadow: 0 14px 34px rgb(30 58 95 / .14); text-align: left; }
.steps li:nth-child(1) { margin-right: 60px; } .steps li:nth-child(2) { margin-left: 60px; } .steps li:nth-child(3) { margin-right: 60px; }
.steps b { font-family: Comfortaa; font-weight: 700; border-radius: 50%; background: #FFD97D; }
.steps strong { font-weight: 800; } .steps svg { color: #2C86BD; }
footer { text-align: left; } footer strong { font-family: Comfortaa; font-weight: 700; }""",
        "art": '<circle cx="1020" cy="60" r="130" fill="#FFE7A8" opacity=".8"/><circle cx="1020" cy="60" r="90" fill="#FFD97D"/>' + _cloud(-70, 20, 1.1, o=.75) + _cloud(930, 330, 1.1, o=.85) + _cloud(-60, 790, 1.5, o=.8) + _cloud(800, 850, 1.5, o=.9),
    },
    "bauhaus": {
        "name": "Bauhaus", "fonts": {"Archivo Black": "", "Space Grotesk": ":wght@500;700"}, "layout": "",
        "css": """
main { background: #F5F1E8; color: #111; font-family: "Space Grotesk"; font-weight: 500; }
header { padding-right: 250px; min-height: 400px; }
h1 { font-family: "Archivo Black"; font-weight: 400; font-size: 7.800rem; letter-spacing: -.03em; line-height: 1; }
h1 em { color: #C92A37; }
.steps { gap: 0; border-top: 8px solid #111; }
.steps li { border-bottom: 4px solid #111; padding-inline: 0; }
.steps b { font-family: "Archivo Black"; font-weight: 400; background: #C92A37; color: #fff; border-radius: 50%; }
.steps li:nth-child(2) b { background: #1D4ED8; border-radius: 0; } .steps li:nth-child(3) b { background: #FACC15; color: #111; border-radius: 50% 50% 0 0; }
footer strong { font-family: "Archivo Black"; font-weight: 400; }""",
        "art": '<rect x="860" width="220" height="220" fill="#1D4ED8"/><path d="M860 0A220 220 0 0 1 1080 220H860z" fill="#FACC15"/><circle cx="970" cy="330" r="110" fill="#C92A37"/><path d="M970 220A110 110 0 0 1 970 440z" fill="#111"/>',
    },
    "brutal": {
        "name": "Neo-brutalism", "fonts": {"Archivo Black": "", "Space Grotesk": ":wght@500;700"}, "layout": "cols",
        "css": """
main { background: #C4A1FF; color: #000; font-family: "Space Grotesk"; font-weight: 500; }
h1 { font-family: "Archivo Black"; font-weight: 400; font-size: 7.800rem; letter-spacing: -.03em; line-height: 1.3; }
h1 em { background: #FDFD96; box-shadow: 0 0 0 4px #000; padding: 0 .12em; box-decoration-break: clone; -webkit-box-decoration-break: clone; }
.why { font-weight: 700; }
.steps { gap: 2.600rem; padding: 10px 6px; }
.steps li { background: #FDFD96; border: 5px solid #000; box-shadow: 12px 12px 0 #000; transform: rotate(-1.500deg); }
.steps li:nth-child(2) { background: #fff; transform: rotate(1deg); } .steps li:nth-child(3) { background: #7FFFD4; transform: rotate(-1deg); }
.steps b { font-family: "Archivo Black"; font-weight: 400; background: #000; color: #fff; }
footer { background: #fff; border: 5px solid #000; padding: 18px 30px; }
footer strong { font-family: "Archivo Black"; font-weight: 400; }""",
        "art": "",
    },
    "notebook": {
        "name": "Hand-drawn", "fonts": {"Caveat": ":wght@700", "Patrick Hand": ""}, "layout": "",
        "css": """
main { background: #FFFDF5; color: #2B2B2B; font-family: "Patrick Hand"; padding-left: 150px; }
h1 { font-family: Caveat; font-weight: 700; font-size: 10.400rem; line-height: .95; }
h1 em { background: linear-gradient(transparent 52%, #FFE45E 52%, #FFE45E 90%, transparent 90%); }
.why { font-size: 3.800rem; } .steps { gap: 1.200rem; }
.steps li { padding: 1rem 0; border-bottom: 4px dashed #8DB4DA; }
.steps b { font-family: Caveat; font-weight: 700; font-size: 6rem; color: #C43D16; border: 5px solid #C43D16; border-radius: 58% 42% 55% 45% / 48% 56% 44% 52%; }
.steps strong { font-family: Caveat; font-weight: 700; font-size: 5rem; line-height: 1; } .steps span { font-size: 3.200rem; line-height: 1.15; } .steps svg { color: #C43D16; }
footer { font-size: 31px; } footer strong { font-family: Caveat; font-weight: 700; font-size: 46px; line-height: 1; }""",
        "art": '<defs><pattern id="l" width="1080" height="54" patternUnits="userSpaceOnUse"><path d="M0 53H1080" stroke="#D9E6F3" stroke-width="2"/></pattern></defs><rect width="1080" height="1080" fill="url(#l)"/><path d="M112 0V1080" stroke="#F0A08C" stroke-width="3"/>'
               '<g fill="#E9E5D8"><circle cx="54" cy="150" r="20"/><circle cx="54" cy="540" r="20"/><circle cx="54" cy="930" r="20"/></g>',
    },
}

# Largest text that still fits: shrink until the headline keeps to its share and nothing spills out of its box.
FIT = """() => {
  const root = document.documentElement, q = (s) => [...document.querySelectorAll(s)];
  const fits = () => document.querySelector('h1').offsetHeight <= 330
    && q('h1, .why, .steps li, .steps strong, .steps span, footer, footer p, footer div').every((e) => e.scrollWidth <= e.clientWidth + 2 || !e.clientWidth)
    && q('.steps li > *').every((e) => e.offsetTop >= 12 && e.offsetTop + e.offsetHeight <= e.parentElement.clientHeight - 12)
    && document.querySelector('.steps').scrollHeight <= document.querySelector('.steps').clientHeight + 14
    && document.querySelector('footer').getBoundingClientRect().bottom <= 1081;
  for (let s = 11.5; s >= 7.8; s -= 0.15) { root.style.fontSize = s + 'px'; if (fits()) return s; }
  return 0;
}"""

# What the AI has to write, with the longest text the designs are made for
LIMITS = {"headline": 62, "why": 115, "cta": 30}
STEP_LIMITS = {"label": 26, "text": 58}


def check_words(words: dict) -> dict:
    """Keep only the fields the designs use, and reject text that is missing or too long to read on a phone."""
    def text(source, key, limit):
        value = source.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"The draft is missing its {key}")
        value = " ".join(value.split())
        if len(value) > limit:
            raise ValueError(f"The draft's {key} is too long for the image ({len(value)} letters, limit {limit})")
        return value

    steps = words.get("steps")
    if not isinstance(steps, list) or len(steps) != 3 or not all(isinstance(s, dict) for s in steps):
        raise ValueError("The draft needs exactly 3 steps")
    clean = {k: text(words, k, n) for k, n in LIMITS.items()}
    clean["steps"] = [{**{k: text(s, k, n) for k, n in STEP_LIMITS.items()},
                       "icon": s.get("icon") if s.get("icon") in ICONS else "check"} for s in steps]
    highlight = words.get("highlight")
    clean["highlight"] = highlight if isinstance(highlight, str) and highlight and highlight in clean["headline"] else ""
    return clean


def pick_style(recent: list[str]) -> str:
    """A random design that wasn't used lately."""
    return random.choice([s for s in STYLES if s not in recent] or list(STYLES))


def build_html(style: str, words: dict, brand: str, domain: str) -> str:
    s = STYLES[style]
    headline = escape(words["headline"])
    if words["highlight"]:
        mark = escape(words["highlight"])
        headline = headline.replace(mark, f"<em{' class=keep' if len(mark) <= 16 else ''}>{mark}</em>", 1)
    steps = "".join(
        f'<li><b>{i}</b><div><strong>{escape(step["label"])}</strong><span>{escape(step["text"])}</span></div>'
        f'<i><svg viewBox="0 0 24 24">{ICONS[step["icon"]]}</svg></i></li>'
        for i, step in enumerate(words["steps"], 1))
    families = "&".join(f"family={name.replace(' ', '+')}{weights}" for name, weights in s["fonts"].items())
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{families}&display=block">'
        f'<style>{BASE}{s["css"]}</style></head><body><main class="{s["layout"]}">'
        f'<div class="art"><svg viewBox="0 0 1080 1080">{s["art"]}</svg></div>'
        f'<header><h1>{headline}</h1><p class="why">{escape(words["why"])}</p></header><ol class="steps">{steps}</ol>'
        f'<footer><div><strong>{escape(brand)}</strong>{escape(domain)}</div><p>{escape(words["cta"])}</p></footer></main></body></html>'
    )
