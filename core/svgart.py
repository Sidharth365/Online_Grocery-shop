"""Lightweight SVG artwork used for sample catalogue images.

The shopkeeper replaces these with real product photographs through the
dashboard; they exist so a fresh install never shows broken images.
"""
from html import escape


def _head(size: int = 700) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}">'
    )


def _defs(c1: str, c2: str, accent: str = "#f7e7b0") -> str:
    return (
        "<defs>"
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#fcfaf3"/><stop offset="1" stop-color="#f1e8d6"/>'
        "</linearGradient>"
        '<radialGradient id="body" cx="36%" cy="28%" r="82%">'
        f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/>'
        "</radialGradient>"
        f'<linearGradient id="accent" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{accent}"/><stop offset="1" stop-color="{c2}"/>'
        "</linearGradient>"
        "</defs>"
    )


def _backdrop() -> str:
    return (
        '<rect width="700" height="700" rx="28" fill="url(#bg)"/>'
        '<circle cx="350" cy="330" r="245" fill="#ffffff" opacity="0.55"/>'
        '<ellipse cx="350" cy="560" rx="190" ry="28" fill="#0b3a24" opacity="0.10"/>'
    )


def _leaf(x: float, y: float, scale: float = 1.0, rotate: float = -25) -> str:
    return (
        f'<g transform="translate({x} {y}) rotate({rotate}) scale({scale})">'
        '<path d="M0 0 C46 -18 84 6 92 44 C48 62 8 44 0 0 Z" fill="#2f8f4e"/>'
        '<path d="M6 4 C36 10 62 26 82 42" stroke="#1f6b3a" stroke-width="3" fill="none"/>'
        "</g>"
    )


def _label(text: str, y: int = 512) -> str:
    if not text:
        return ""
    safe = escape(text[:26])
    return (
        f'<rect x="200" y="{y}" width="300" height="46" rx="23" fill="#ffffff" opacity="0.92"/>'
        f'<text x="350" y="{y + 30}" text-anchor="middle" font-family="Georgia, serif" '
        f'font-size="21" fill="#0b3a24">{safe}</text>'
    )


def _body_sphere() -> str:
    return (
        '<circle cx="350" cy="360" r="168" fill="url(#body)"/>'
        '<ellipse cx="296" cy="292" rx="52" ry="34" fill="#ffffff" opacity="0.28" transform="rotate(-28 296 292)"/>'
        + _leaf(330, 210, 1.0, -40)
        + '<rect x="342" y="182" width="12" height="46" rx="6" fill="#2f6b3c"/>'
    )


def _body_leafy() -> str:
    groups = [
        '<circle cx="350" cy="380" r="150" fill="url(#body)"/>',
        '<circle cx="272" cy="330" r="86" fill="url(#body)" opacity="0.92"/>',
        '<circle cx="424" cy="336" r="92" fill="url(#body)" opacity="0.92"/>',
        '<circle cx="350" cy="262" r="74" fill="url(#body)" opacity="0.95"/>',
        '<path d="M250 330 C300 300 400 300 452 342" stroke="#1f6b3a" stroke-width="4" opacity="0.35" fill="none"/>',
        '<path d="M300 432 C340 392 380 372 410 330" stroke="#1f6b3a" stroke-width="3" opacity="0.25" fill="none"/>',
    ]
    return "".join(groups)


def _body_root() -> str:
    return (
        '<path d="M300 250 C296 380 322 500 350 560 C378 500 404 380 400 250 Z" fill="url(#body)"/>'
        '<path d="M318 262 C314 372 330 470 348 522" stroke="#ffffff" stroke-width="14" opacity="0.2" fill="none"/>'
        + _leaf(300, 236, 0.62, -78)
        + _leaf(356, 230, 0.6, -50)
        + _leaf(392, 246, 0.55, -14)
    )


def _body_long() -> str:
    return (
        '<g transform="rotate(16 350 360)">'
        '<rect x="268" y="170" width="164" height="392" rx="82" fill="url(#body)"/>'
        '<rect x="292" y="206" width="34" height="290" rx="17" fill="#ffffff" opacity="0.22"/>'
        "</g>"
        + _leaf(414, 196, 0.6, 32)
    )


def _body_bottle() -> str:
    return (
        '<rect x="282" y="238" width="136" height="320" rx="34" fill="url(#body)"/>'
        '<rect x="314" y="168" width="72" height="84" rx="14" fill="url(#body)"/>'
        '<rect x="306" y="146" width="88" height="34" rx="12" fill="#14532d"/>'
        '<rect x="286" y="330" width="128" height="128" rx="14" fill="#fdf8ec"/>'
        '<circle cx="350" cy="378" r="26" fill="#e08a2e" opacity="0.8"/>'
        '<rect x="310" y="414" width="80" height="8" rx="4" fill="#146b40" opacity="0.4"/>'
        '<rect x="322" y="430" width="56" height="8" rx="4" fill="#146b40" opacity="0.25"/>'
        '<rect x="306" y="262" width="18" height="228" rx="9" fill="#ffffff" opacity="0.3"/>'
    )


def _body_box() -> str:
    return (
        '<rect x="238" y="226" width="224" height="300" rx="26" fill="url(#body)"/>'
        '<rect x="238" y="226" width="224" height="70" rx="26" fill="#ffffff" opacity="0.16"/>'
        '<rect x="266" y="330" width="168" height="102" rx="16" fill="#fdf8ec"/>'
        '<circle cx="350" cy="366" r="22" fill="#146b40" opacity="0.85"/>'
        '<rect x="290" y="398" width="120" height="8" rx="4" fill="#8aa294"/>'
        '<rect x="310" y="412" width="80" height="7" rx="3" fill="#c3cfc6"/>'
        '<rect x="258" y="250" width="60" height="10" rx="5" fill="#ffffff" opacity="0.35"/>'
    )


def _body_bag() -> str:
    return (
        '<path d="M236 258 L464 258 L486 512 C486 540 460 554 434 554 L266 554 '
        'C240 554 214 540 214 512 Z" fill="url(#body)"/>'
        '<path d="M236 258 L260 214 L292 250 L322 208 L352 250 L384 208 L414 250 L440 214 L464 258 Z" '
        'fill="#ffffff" opacity="0.22"/>'
        '<rect x="262" y="342" width="176" height="118" rx="18" fill="#fdf8ec"/>'
        '<circle cx="350" cy="382" r="24" fill="#b3261e" opacity="0.75"/>'
        '<rect x="286" y="416" width="128" height="9" rx="4" fill="#8aa294"/>'
        '<rect x="306" y="432" width="88" height="7" rx="3" fill="#c3cfc6"/>'
        '<ellipse cx="274" cy="300" rx="18" ry="46" fill="#ffffff" opacity="0.18"/>'
    )


def _body_bread() -> str:
    return (
        '<path d="M198 404 C198 292 268 236 350 236 C432 236 502 292 502 404 '
        'C502 482 440 512 350 512 C260 512 198 482 198 404 Z" fill="url(#body)"/>'
        '<path d="M272 300 C296 330 300 366 292 400" stroke="#a4662e" stroke-width="9" opacity="0.45" fill="none"/>'
        '<path d="M350 282 C374 316 378 352 370 388" stroke="#a4662e" stroke-width="9" opacity="0.45" fill="none"/>'
        '<path d="M428 300 C452 330 456 366 448 400" stroke="#a4662e" stroke-width="9" opacity="0.45" fill="none"/>'
        '<ellipse cx="286" cy="300" rx="42" ry="20" fill="#ffffff" opacity="0.22" transform="rotate(-18 286 300)"/>'
    )


def _body_bar() -> str:
    return (
        '<rect x="222" y="268" width="256" height="184" rx="22" fill="url(#body)"/>'
        '<rect x="222" y="316" width="256" height="34" fill="#fdf8ec" opacity="0.9"/>'
        '<rect x="222" y="382" width="256" height="14" fill="#ffffff" opacity="0.25"/>'
        '<circle cx="350" cy="368" r="26" fill="#14532d"/>'
        '<rect x="250" y="288" width="80" height="9" rx="4" fill="#ffffff" opacity="0.3"/>'
    )


def _body_jar() -> str:
    return (
        '<rect x="264" y="256" width="172" height="278" rx="34" fill="url(#body)"/>'
        '<rect x="252" y="214" width="196" height="60" rx="18" fill="#14532d"/>'
        '<rect x="284" y="330" width="132" height="132" rx="16" fill="#fdf8ec"/>'
        '<circle cx="350" cy="372" r="24" fill="#e0a12a"/>'
        '<rect x="306" y="418" width="88" height="9" rx="4" fill="#8aa294"/>'
        '<rect x="326" y="436" width="48" height="7" rx="3" fill="#c3cfc6"/>'
        '<rect x="282" y="286" width="16" height="210" rx="8" fill="#ffffff" opacity="0.25"/>'
    )


def _body_tube() -> str:
    return (
        '<path d="M258 262 L442 262 L420 526 C418 544 404 552 386 552 L314 552 '
        'C296 552 282 544 280 526 Z" fill="url(#body)"/>'
        '<rect x="322" y="212" width="56" height="60" rx="10" fill="url(#body)"/>'
        '<rect x="312" y="196" width="76" height="28" rx="10" fill="#14532d"/>'
        '<rect x="276" y="360" width="148" height="112" rx="16" fill="#fdf8ec"/>'
        '<circle cx="350" cy="398" r="22" fill="#2f8f4e"/>'
        '<rect x="302" y="434" width="96" height="9" rx="4" fill="#8aa294"/>'
        '<path d="M258 262 L442 262" stroke="#ffffff" stroke-width="8" opacity="0.3"/>'
    )


def _body_sack() -> str:
    return (
        '<path d="M250 300 C250 272 276 254 304 254 L396 254 C424 254 450 272 450 300 '
        'L470 512 C472 540 450 558 422 558 L278 558 C250 558 228 540 230 512 Z" fill="url(#body)"/>'
        '<path d="M296 254 C310 222 390 222 404 254" stroke="#ffffff" stroke-width="10" opacity="0.35" fill="none"/>'
        '<rect x="268" y="342" width="164" height="118" rx="16" fill="#fdf8ec"/>'
        '<circle cx="350" cy="382" r="22" fill="#146b40" opacity="0.85"/>'
        '<rect x="292" y="414" width="116" height="9" rx="4" fill="#8aa294"/>'
        '<rect x="314" y="430" width="72" height="7" rx="3" fill="#c3cfc6"/>'
        '<path d="M250 300 L470 512" stroke="#ffffff" stroke-width="3" opacity="0.12" fill="none"/>'
        '<path d="M450 300 L230 512" stroke="#ffffff" stroke-width="3" opacity="0.12" fill="none"/>'
    )


def _body_can() -> str:
    return (
        '<rect x="278" y="226" width="144" height="300" rx="26" fill="url(#body)"/>'
        '<ellipse cx="350" cy="238" rx="72" ry="20" fill="#ffffff" opacity="0.45"/>'
        '<rect x="278" y="316" width="144" height="118" fill="#fdf8ec"/>'
        '<circle cx="350" cy="360" r="26" fill="#146b40" opacity="0.85"/>'
        '<rect x="308" y="402" width="84" height="9" rx="4" fill="#8aa294"/>'
        '<rect x="292" y="252" width="14" height="240" rx="7" fill="#ffffff" opacity="0.28"/>'
    )


KINDS = {
    "sphere": _body_sphere,
    "leafy": _body_leafy,
    "root": _body_root,
    "long": _body_long,
    "bottle": _body_bottle,
    "box": _body_box,
    "bag": _body_bag,
    "bread": _body_bread,
    "bar": _body_bar,
    "jar": _body_jar,
    "tube": _body_tube,
    "sack": _body_sack,
    "can": _body_can,
}


def product_image(kind: str, colors: tuple[str, str], label: str = "", accent: str = "#f7e7b0") -> str:
    """Return an SVG document for a product/category placeholder."""
    c1, c2 = colors
    draw = KINDS.get(kind, _body_sphere)
    return (
        _head()
        + _defs(c1, c2, accent)
        + _backdrop()
        + draw()
        + _label(label)
        + "</svg>"
    )
