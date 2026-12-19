#!/usr/bin/env python3
"""
Generate an animated Edo-era Japan cozy onsen SVG widget for noblebrown-69's
GitHub profile README. Uses Python 3 standard library only (zero pip installs).
"""

from __future__ import annotations

import argparse
import datetime
import html
import xml.etree.ElementTree as ET
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = "noblebrown-69"
GRAPHQL_URL = "https://api.github.com/graphql"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    createdAt
    repositories(privacy: PUBLIC) {
      totalCount
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        out = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL)
        if out.strip():
            return out.strip()
    except Exception:
        pass
    raise RuntimeError("No GITHUB_TOKEN / GH_TOKEN environment variable found and 'gh auth token' unavailable.")


def fetch_github_user(login: str, token: str) -> dict[str, Any]:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "edo-onsen-readme-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body["data"]["user"]


def compute_stats(user: dict[str, Any]) -> dict[str, Any]:
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    week_contribs = sum(d["contributionCount"] for d in days[-7:])
    total_year = int(cal["totalContributions"])

    # Current streak: if today has 0 so far, allow streak through yesterday
    streak = 0
    i = len(days) - 1
    if i >= 0 and days[i]["contributionCount"] == 0:
        i -= 1
    while i >= 0 and days[i]["contributionCount"] > 0:
        streak += 1
        i -= 1

    # Water temp (36°C cool -> 43°C steaming) & 12-block heat meter
    if week_contribs == 0:
        temp_c = 36
        blocks = 2
        mood = "steeping"
        mood_color = "#8fa8c8"
        status_dot = "#8fa8c8"
    elif week_contribs < 10:
        temp_c = 38
        blocks = 5
        mood = "warming up"
        mood_color = "#7cc99a"
        status_dot = "#7cc99a"
    elif week_contribs < 25:
        temp_c = 40
        blocks = 8
        mood = "warm & steady"
        mood_color = "#e6b95c"
        status_dot = "#e6b95c"
    elif week_contribs < 50:
        temp_c = 41
        blocks = 10
        mood = "soaking & shipping"
        mood_color = "#e6b95c"
        status_dot = "#e6b95c"
    else:
        temp_c = 42 if week_contribs < 90 else 43
        blocks = 11 if week_contribs < 90 else 12
        mood = "soaking & shipping"
        mood_color = "#f0a04b"
        status_dot = "#f0a04b"

    return {
        "login": user.get("login", USERNAME),
        "week_contribs": week_contribs,
        "streak": streak,
        "total_year": total_year,
        "public_repos": int(user.get("repositories", {}).get("totalCount", 0)),
        "temp_c": temp_c,
        "blocks": blocks,
        "mood": mood,
        "mood_color": mood_color,
        "status_dot": status_dot,
    }


class PixelCanvas:
    """Helper to emit crisp pixel-art <rect>s on a 4px grid inside the scene viewport."""

    def __init__(self, ox: int, oy: int, scale: int = 4) -> None:
        self.ox = ox
        self.oy = oy
        self.s = scale
        self.rects: list[str] = []

    def px(self, x: int, y: int, w: int, h: int, fill: str, opacity: float | None = None) -> None:
        op = f' opacity="{opacity}"' if opacity is not None else ""
        self.rects.append(
            f'<rect x="{self.ox + x * self.s}" y="{self.oy + y * self.s}" '
            f'width="{w * self.s}" height="{h * self.s}" fill="{fill}"{op}/>'
        )

    def sprite(self, x0: int, y0: int, rows: list[str], palette: dict[str, str]) -> None:
        """Render an ASCII-art pixel sprite with run-length horizontal merging."""
        for dy, row in enumerate(rows):
            x = 0
            n = len(row)
            while x < n:
                ch = row[x]
                if ch in palette:
                    run = 1
                    while x + run < n and row[x + run] == ch:
                        run += 1
                    self.px(x0 + x, y0 + dy, run, 1, palette[ch])
                    x += run
                else:
                    x += 1

    def render(self) -> str:
        return "\n      ".join(self.rects)


def build_scene_layers() -> dict[str, str]:
    # Scene viewport: x=14..450 (436px = 109 cols * 4), y=44..288 (244px = 61 rows * 4)
    ox, oy, s = 14, 44, 4

    bg = PixelCanvas(ox, oy, s)
    # 1. Night sky bands (rows 0..30)
    sky_bands = [
        (0, 6, "#080b14"),
        (6, 5, "#0c1120"),
        (11, 5, "#11182c"),
        (16, 5, "#161f36"),
        (21, 5, "#1c243a"),
        (26, 6, "#23283c"),
    ]
    for y, h, col in sky_bands:
        bg.px(0, y, 109, h, col)

    # 2. Crescent moon (top right-ish, cols 90..97, rows 3..10)
    moon_sprite = [
        "...YYYY...",
        ".YYYYYY...",
        ".YYYY.....",
        "YYYY......",
        "YYYY......",
        "YYYY......",
        ".YYYY.....",
        ".YYYYYY...",
        "...YYYY...",
    ]
    bg.sprite(89, 3, moon_sprite, {"Y": "#f7edd1"})

    # 3. Distant Mt. Fuji silhouette (cols 56..108, rows 14..27) — clearly legible against night sky
    fuji_rows = [
        (14, 80, 6, "#e3ebf7"),
        (15, 78, 10, "#d8e3f2"),
        (16, 76, 14, "#c6d4ea"),
        (17, 74, 18, "#a9bbd6"),
        (18, 72, 22, "#293857"),
        (19, 70, 26, "#273552"),
        (20, 67, 32, "#24314c"),
        (21, 64, 38, "#212e47"),
        (22, 61, 44, "#1e2a42"),
        (23, 58, 50, "#1c263c"),
        (24, 55, 54, "#192336"),
        (25, 52, 57, "#161f31"),
    ]
    for y, x, w, col in fuji_rows:
        bg.px(x, y, w, 1, col)
    # Subtle moonlit right-slope rim on Fuji
    for y, x in [(18, 92), (19, 94), (20, 97), (21, 100), (22, 103), (23, 106)]:
        bg.px(x, y, 2, 1, "#3b4f78")
    # Jagged snow cap tongues onto Fuji
    for x, y, w, h in [(75, 18, 3, 2), (81, 18, 4, 2), (87, 18, 3, 1), (78, 19, 2, 1), (84, 19, 2, 1)]:
        bg.px(x, y, w, h, "#b9c9e0")

    # Distant dark foothill ridge
    ridge = [
        (24, 34, 24, "#121826"),
        (25, 30, 32, "#101624"),
        (26, 26, 83, "#0f1522"),
        (27, 26, 83, "#0d121e"),
    ]
    for y, x, w, col in ridge:
        bg.px(x, y, w, 1, col)

    # 4. Traditional Edo Cedar Fence (itamibei) behind the pool (cols 36..108, rows 27..37)
    # Dark kawara tile cap on fence
    bg.px(36, 27, 73, 1, "#2a3142")
    bg.px(36, 28, 73, 1, "#191e2b")
    # Cedar vertical boards
    bg.px(36, 29, 73, 9, "#3a2519")
    for fx in range(37, 108, 3):
        bg.px(fx, 29, 1, 9, "#4b3121")
        bg.px(fx + 2, 29, 1, 9, "#2d1c13")
    # Horizontal fence rails
    bg.px(36, 30, 73, 1, "#573926")
    bg.px(36, 35, 73, 1, "#2a1a11")
    # Fence posts
    for px in (44, 64, 84, 102):
        bg.px(px, 28, 2, 10, "#24160e")
        bg.px(px, 28, 1, 10, "#4d3322")

    # 5. Bamboo stalks & Japanese black pine silhouettes on far right
    # Bamboo stalks
    for bx, top_y in [(98, 14), (101, 11), (105, 16)]:
        bg.px(bx, top_y, 2, 38 - top_y, "#1e3329")
        bg.px(bx, top_y, 1, 38 - top_y, "#2c4a3b")
        for ny in range(top_y + 3, 37, 4):
            bg.px(bx, ny, 2, 1, "#41634e")
    # Bamboo leaves
    bamboo_leaves = [
        (94, 16, 4, 1), (95, 17, 3, 1), (96, 21, 3, 1), (102, 13, 5, 1),
        (103, 14, 4, 1), (99, 18, 4, 1), (104, 20, 4, 1), (95, 24, 3, 1),
    ]
    for x, y, w, h in bamboo_leaves:
        bg.px(x, y, w, h, "#294637")

    # Overhanging pine bough at top right (cols 96..108, rows 0..8)
    pine_sprite = [
        "....PPPPPPPPP",
        "..PPPPPPPPPPP",
        "PPPPPP..PPPPP",
        "..PPP....PPPP",
        ".........PPPP",
        "..........PPP",
    ]
    bg.sprite(96, 0, pine_sprite, {"P": "#12211d"})

    # 6. Traditional Edo Bathhouse Pavilion (left side: cols 0..38, rows 7..41)
    # Sweeping kawara tiled roof
    roof_rows = [
        (7, 0, 26, "#1b2130"),
        (8, 0, 29, "#273044"),
        (9, 0, 32, "#1c2333"),
        (10, 0, 35, "#2b354b"),
        (11, 0, 37, "#1e2536"),
        (12, 0, 39, "#2e3951"),
        (13, 0, 41, "#1c2333"),
        (14, 0, 43, "#2a3449"),
        (15, 0, 44, "#171d2b"),
        (16, 0, 45, "#333f58"),  # upturned eave highlight
    ]
    for y, x, w, col in roof_rows:
        bg.px(x, y, w, 1, col)
    # Upturned eave corner tip
    bg.px(44, 15, 2, 1, "#3b4863")
    bg.px(45, 14, 1, 1, "#e6b95c")  # tiny gold roof finial glint
    # Vertical tile ribs on roof
    for rx in range(2, 40, 4):
        bg.px(rx, 9, 1, 7, "#141925")
    # Dark roof underside shadow & cedar rafters
    bg.px(0, 17, 42, 2, "#24160e")
    for rx in range(2, 40, 3):
        bg.px(rx, 17, 2, 1, "#4e3220")

    # Bathhouse wall & timber frame (cols 0..32, rows 19..36)
    bg.px(0, 19, 32, 17, "#2e1d13")
    # Warm cedar vertical planks
    for wx in range(0, 32, 4):
        bg.px(wx, 19, 1, 17, "#3f291c")
    # Corner & main cedar posts
    bg.px(1, 19, 3, 19, "#523523")
    bg.px(2, 19, 1, 19, "#6b462e")
    bg.px(29, 19, 3, 19, "#523523")
    bg.px(30, 19, 1, 19, "#6b462e")
    # Horizontal lintel & sill beams
    bg.px(0, 19, 33, 2, "#462d1e")
    bg.px(0, 33, 33, 2, "#462d1e")

    # Glowing warm Shoji paper window (cols 6..26, rows 21..32)
    bg.px(6, 21, 21, 12, "#26170f")  # window frame
    # Inner glowing warm paper gradient
    bg.px(7, 22, 19, 3, "#d68b34")
    bg.px(7, 25, 19, 4, "#ebb14d")
    bg.px(7, 29, 19, 3, "#f7cf77")
    # Soft silhouette inside shoji (warm candle glow center)
    bg.px(13, 26, 7, 5, "#ffe49e")
    # Shoji kumiko wooden lattice
    for lx in (11, 16, 21):
        bg.px(lx, 22, 1, 10, "#3b2416")
    for ly in (25, 29):
        bg.px(7, ly, 19, 1, "#3b2416")

    # Noren (traditional split crimson bathhouse curtain) hanging by right doorway / porch
    bg.px(32, 19, 5, 1, "#4a2e1d")  # bamboo rod
    bg.px(32, 20, 2, 7, "#9e2b2b")
    bg.px(35, 20, 2, 7, "#9e2b2b")
    bg.px(32, 20, 1, 6, "#b83636")
    bg.px(35, 20, 1, 6, "#b83636")

    # Wooden Engawa deck / steps leading to pool (cols 0..34, rows 35..41)
    bg.px(0, 35, 35, 2, "#63412b")
    bg.px(0, 35, 35, 1, "#7c5236")
    bg.px(0, 37, 33, 2, "#452c1d")
    bg.px(0, 39, 28, 2, "#2f1e14")
    # Wooden bucket (oke) & folded towel resting on the deck
    bg.px(8, 33, 5, 3, "#8a5d3b")
    bg.px(9, 33, 3, 1, "#b07c52")
    bg.px(8, 34, 5, 1, "#3d2719")  # iron hoop
    bg.px(15, 34, 4, 2, "#e8e2d5")  # folded white towel
    bg.px(15, 34, 4, 1, "#f7f3eb")

    # 7. Hot Spring Mineral Water (cols 12..108, rows 41..60)
    water_bands = [
        (41, 3, "#163844"),
        (44, 4, "#1b4552"),
        (48, 4, "#205261"),
        (52, 4, "#1b4754"),
        (56, 5, "#153844"),
    ]
    for y, h, col in water_bands:
        bg.px(12, y, 97, h, col)

    # Warm golden lantern reflection shimmering on the left water surface
    for rx, ry, rw, col in [
        (35, 43, 9, "#7d5b34"),
        (37, 45, 7, "#a6793b"),
        (34, 48, 10, "#6e5130"),
        (38, 51, 6, "#8c6535"),
        (36, 54, 5, "#59432a"),
    ]:
        bg.px(rx, ry, rw, 1, col)

    # 8. Natural River-Stone Rotenburo Rim (back rim + foreground boulders)
    # Back stone rim (cols 28..108, rows 36..41)
    back_stones = [
        (28, 38, 8, 4, "#4b505a", "#656b78", "#2f333b"),
        (35, 37, 10, 5, "#555a66", "#707785", "#353942"),
        (44, 38, 9, 4, "#454a54", "#5d6370", "#2c3038"),
        (52, 37, 11, 5, "#505661", "#6b7280", "#32363f"),
        (62, 38, 10, 4, "#474c56", "#606673", "#2e323a"),
        (71, 37, 11, 5, "#575d69", "#737a8a", "#363b45"),
        (81, 36, 12, 6, "#4d525e", "#686f7d", "#30343d"),
        (92, 35, 17, 8, "#454a54", "#5e6573", "#2a2e36"),
    ]
    for sx, sy, sw, sh, mid, hi, lo in back_stones:
        bg.px(sx + 1, sy, sw - 2, 1, hi)
        bg.px(sx, sy + 1, sw, sh - 2, mid)
        bg.px(sx + 1, sy + sh - 1, sw - 2, 1, lo)
    # Moss patches on back stones
    for mx, my, mw in [(37, 37, 3), (55, 37, 4), (74, 37, 3), (84, 36, 4), (96, 35, 5)]:
        bg.px(mx, my, mw, 1, "#3d5942")

    # Foreground boulders (bottom-left and bottom-right)
    fg_stones = [
        (0, 41, 18, 20, "#3a3e47", "#535866", "#23262e"),
        (14, 47, 11, 14, "#474c57", "#626875", "#2a2e36"),
        (21, 53, 9, 8, "#3e434d", "#575e6b", "#262a33"),
        (94, 49, 15, 12, "#424752", "#5c6270", "#282c36"),
        (87, 54, 10, 7, "#4d535f", "#686f7d", "#2f333d"),
    ]
    for sx, sy, sw, sh, mid, hi, lo in fg_stones:
        bg.px(sx + 1, sy, sw - 2, 1, hi)
        bg.px(sx, sy + 1, sw, sh - 2, mid)
        bg.px(sx, sy + sh - 1, sw, 1, lo)
    # Moss on foreground rocks
    for mx, my, mw in [(4, 41, 5), (16, 47, 4), (97, 49, 4)]:
        bg.px(mx, my, mw, 1, "#3a543f")

    # 9. Bamboo Kakehi (water spout on right stone wall, cols 89..106, rows 32..39)
    # Support Y-post
    bg.px(95, 36, 2, 6, "#5c693b")
    bg.px(95, 36, 1, 6, "#788a4d")
    # Slanted bamboo pipe
    for i in range(13):
        bx = 90 + i
        by = 36 - (i // 4)
        bg.px(bx, by, 2, 2, "#6c7c45")
        bg.px(bx, by, 2, 1, "#8fa35e")
    # Bamboo dark bore opening
    bg.px(89, 36, 1, 2, "#2a331a")

    # === ANIMATED LAYER 1: Hanging Crimson Chōchin Lantern ===
    lantern = PixelCanvas(ox, oy, s)
    # Cord from eave
    lantern.px(40, 17, 1, 2, "#1c1816")
    # Top cap
    lantern.px(38, 19, 5, 1, "#1a1615")
    # Glowing crimson-gold lantern body
    lantern.px(37, 20, 7, 1, "#b83232")
    lantern.px(37, 21, 7, 1, "#d94a38")
    lantern.px(38, 21, 5, 1, "#f28c46")
    lantern.px(37, 22, 7, 1, "#b83232")
    lantern.px(37, 23, 7, 1, "#e05a3a")
    lantern.px(38, 23, 5, 1, "#ffd275")  # bright core
    lantern.px(37, 24, 7, 1, "#b83232")
    lantern.px(37, 25, 7, 1, "#c93b32")
    lantern.px(38, 25, 5, 1, "#eb7c40")
    # Bottom cap & tassel
    lantern.px(38, 26, 5, 1, "#1a1615")
    lantern.px(40, 27, 1, 2, "#e6b95c")

    # === ANIMATED LAYER 2: Soaking Samurai / Ronin with Tenugui Towel ===
    samurai = PixelCanvas(ox, oy, s)
    # Centered around cols 51..64, rows 32..46
    samurai_sprite = [
        "....TTTTTT....",  # folded white tenugui towel on head
        "...TWWWWWWt...",
        "...tDDDDDDt...",
        "...HHHHHHHH...",  # dark hair crown
        "..HHHHHHHHHH..",
        "..HSSSSSSSSh..",  # forehead
        "..HSSSSSSSSh..",  # peaceful closed eyes row
        "..HSrSSSSrSh..",  # rosy cheeks from warm bath
        "...HSSmmSSh...",  # gentle serene smile
        "....SSSSSS....",  # chin / neck
        "..ssssssssss..",  # warm relaxed shoulders
        ".ssssssssssss.",
        ".ssssssssssss.",
    ]
    sam_pal = {
        "T": "#f7f3eb",  # towel top highlight
        "W": "#e6dfd1",  # towel mid
        "t": "#bfb7a6",  # towel fold shadow
        "D": "#9c9484",  # towel underside
        "H": "#181a24",  # dark hair
        "h": "#232736",  # shaded hair edge
        "S": "#edc49e",  # warm skin
        "s": "#dfa97e",  # shoulder skin slightly shaded
        "r": "#e07b6e",  # rosy onsen cheeks
        "m": "#b87e5c",  # peaceful smile / mouth
    }
    samurai.sprite(50, 34, samurai_sprite, sam_pal)
    # Hair sheen pixel
    samurai.px(54, 37, 2, 1, "#2f3447")
    # Peaceful closed-happy curved eyes (serene onsen bliss)
    samurai.px(54, 40, 2, 1, "#2b201c")
    samurai.px(58, 40, 2, 1, "#2b201c")
    # Tiny topknot bun peeking behind towel
    samurai.px(56, 33, 2, 1, "#181a24")
    # Waterline foam ring around shoulders
    samurai.px(49, 46, 16, 1, "#89c4cf", opacity=0.75)
    samurai.px(51, 47, 12, 1, "#4a8fa0", opacity=0.6)

    # === ANIMATED LAYER 3: Floating Wooden Sake Tray (tokkuri + ochoko) ===
    tray = PixelCanvas(ox, oy, s)
    tray_sprite = [
        "...CC.....",  # tokkuri top
        "...RR.....",  # crimson band
        "..CCCC....",  # tokkuri body
        "..CCCC.cc.",  # tokkuri + ochoko cup
        "WWWWWWWWWW",  # cedar tray top
        ".dddddddd.",  # tray shadow
    ]
    tray_pal = {
        "C": "#ede6d8",
        "R": "#b83232",
        "c": "#e6decb",
        "W": "#8c5c38",
        "d": "#57361f",
    }
    tray.sprite(69, 48, tray_sprite, tray_pal)
    # Subtle water reflection under tray
    tray.px(69, 54, 10, 1, "#7ab8c4", opacity=0.45)

    # === ANIMATED LAYER 4: Water Stream & Splash from Bamboo Kakehi ===
    spout_a = PixelCanvas(ox, oy, s)
    spout_a.px(88, 37, 2, 2, "#8fd1de", opacity=0.85)
    spout_a.px(87, 39, 2, 3, "#a8e0eb", opacity=0.9)
    spout_a.px(86, 42, 2, 3, "#7ac2d1", opacity=0.85)
    spout_a.px(84, 45, 6, 1, "#d9f4f9", opacity=0.85)
    spout_a.px(83, 44, 1, 1, "#ffffff", opacity=0.8)
    spout_a.px(90, 44, 1, 1, "#ffffff", opacity=0.8)

    spout_b = PixelCanvas(ox, oy, s)
    spout_b.px(88, 37, 2, 2, "#a8e0eb", opacity=0.9)
    spout_b.px(87, 39, 2, 3, "#7ac2d1", opacity=0.85)
    spout_b.px(86, 42, 2, 3, "#d9f4f9", opacity=0.9)
    spout_b.px(85, 45, 4, 1, "#ffffff", opacity=0.9)
    spout_b.px(83, 46, 8, 1, "#8fd1de", opacity=0.6)

    return {
        "bg": bg.render(),
        "lantern": lantern.render(),
        "samurai": samurai.render(),
        "tray": tray.render(),
        "spout_a": spout_a.render(),
        "spout_b": spout_b.render(),
    }


def build_svg(stats: dict[str, Any]) -> str:
    layers = build_scene_layers()

    # Build 12 heat-meter blocks for WATER TEMP
    meter_blocks = []
    block_colors = [
        "#a82e2e", "#b83530", "#c74332", "#d45335",
        "#de6538", "#e5783c", "#ea8b42", "#ed9d48",
        "#efae4f", "#f0be58", "#f2cc64", "#f7dc7a",
    ]
    start_x = 482
    y_bar = 229
    for idx in range(12):
        bx = start_x + idx * 28
        if idx < stats["blocks"]:
            fill = block_colors[idx]
            stroke = "none"
        else:
            fill = "#191c24"
            stroke = "#2b303c"
        meter_blocks.append(
            f'<rect x="{bx}" y="{y_bar}" width="24" height="11" rx="2" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
    meter_svg = "\n    ".join(meter_blocks)

    # Twinkling stars in the night sky (outside speech bubble & moon)
    stars_1 = [(38, 54), (92, 58), (140, 56), (168, 62), (206, 110), (352, 60), (424, 74)]
    stars_2 = [(66, 62), (118, 52), (178, 86), (254, 116), (322, 100), (382, 94)]
    stars_3 = [(154, 74), (292, 106), (358, 78), (432, 96)]

    def emit_stars(coords: list[tuple[int, int]], cls: str, fill: str) -> str:
        return "\n      ".join(
            f'<rect class="{cls}" x="{x}" y="{y}" width="3" height="3" fill="{fill}"/>'
            for x, y in coords
        )

    stars_svg = "\n      ".join([
        emit_stars(stars_1, "star-a", "#f5ebd0"),
        emit_stars(stars_2, "star-b", "#c5d6f0"),
        emit_stars(stars_3, "star-c", "#e6b95c"),
    ])

    # Gentle snow / warm ash motes drifting down
    motes = [
        (82, 50, "mote-1"), (164, 46, "mote-2"), (246, 52, "mote-3"),
        (312, 48, "mote-1"), (388, 54, "mote-2"), (428, 46, "mote-3"),
    ]
    motes_svg = "\n      ".join(
        f'<rect class="{cls}" x="{x}" y="{y}" width="3" height="3" rx="1" fill="#e8eef8" opacity="0.55"/>'
        for x, y, cls in motes
    )

    week_str = f'{stats["week_contribs"]:,}'
    streak_str = f'{stats["streak"]:,} {"day" if stats["streak"] == 1 else "days"}'
    year_str = f'{stats["total_year"]:,}'
    temp_str = f'{stats["temp_c"]}°C'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 300" width="840" height="300" role="img" aria-label="Edo Onsen — {html.escape(stats["login"])} GitHub activity">
  <defs>
    <clipPath id="scene-clip">
      <rect x="14" y="44" width="436" height="244" rx="8"/>
    </clipPath>
    <radialGradient id="lantern-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffca66" stop-opacity="0.55"/>
      <stop offset="45%" stop-color="#e6953e" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#e6953e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="moon-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#f7edd1" stop-opacity="0.30"/>
      <stop offset="60%" stop-color="#a8bde0" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#a8bde0" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shoji-glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#f5ba54" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#f5ba54" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="card-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0f1219"/>
      <stop offset="100%" stop-color="#0b0d12"/>
    </linearGradient>
    <linearGradient id="steam-grad" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#d8ecf2" stop-opacity="0.0"/>
      <stop offset="35%" stop-color="#e4f3f7" stop-opacity="0.34"/>
      <stop offset="80%" stop-color="#eef7fa" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0.0"/>
    </linearGradient>
  </defs>

  <style>
    .mono {{
      font-family: "Courier New", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }}
    @keyframes lanternSway {{
      0%, 100% {{ transform: rotate(-2.2deg); }}
      50% {{ transform: rotate(2.2deg); }}
    }}
    @keyframes glowPulse {{
      0%, 100% {{ opacity: 0.85; }}
      50% {{ opacity: 1.0; }}
    }}
    @keyframes soakBob {{
      0%, 100% {{ transform: translateY(0px); }}
      50% {{ transform: translateY(2px); }}
    }}
    @keyframes trayBob {{
      0%, 100% {{ transform: translate(0px, 0px); }}
      50% {{ transform: translate(2px, 2px); }}
    }}
    @keyframes steamRise {{
      0% {{ transform: translateY(10px) translateX(0px); opacity: 0; }}
      20% {{ opacity: 0.75; }}
      70% {{ opacity: 0.45; }}
      100% {{ transform: translateY(-34px) translateX(6px); opacity: 0; }}
    }}
    @keyframes twinkle {{
      0%, 100% {{ opacity: 0.95; }}
      50% {{ opacity: 0.22; }}
    }}
    @keyframes snowDrift {{
      0% {{ transform: translate(0px, 0px); opacity: 0; }}
      15% {{ opacity: 0.65; }}
      85% {{ opacity: 0.45; }}
      100% {{ transform: translate(-22px, 110px); opacity: 0; }}
    }}
    @keyframes rippleSlide {{
      0%, 100% {{ transform: translateX(0px); opacity: 0.5; }}
      50% {{ transform: translateX(8px); opacity: 0.85; }}
    }}
    @keyframes spoutToggleA {{
      0%, 49% {{ opacity: 1; }}
      50%, 100% {{ opacity: 0; }}
    }}
    @keyframes spoutToggleB {{
      0%, 49% {{ opacity: 0; }}
      50%, 100% {{ opacity: 1; }}
    }}
    @keyframes bubbleCycle1 {{
      0%, 30% {{ opacity: 1; }}
      34%, 96% {{ opacity: 0; }}
      100% {{ opacity: 1; }}
    }}
    @keyframes bubbleCycle2 {{
      0%, 32% {{ opacity: 0; }}
      36%, 63% {{ opacity: 1; }}
      67%, 100% {{ opacity: 0; }}
    }}
    @keyframes bubbleCycle3 {{
      0%, 65% {{ opacity: 0; }}
      69%, 96% {{ opacity: 1; }}
      100% {{ opacity: 0; }}
    }}
    @keyframes dotPulse {{
      0%, 100% {{ opacity: 1; }}
      50% {{ opacity: 0.45; }}
    }}

    .lantern-group {{
      transform-origin: 176px 112px;
      animation: lanternSway 5.5s ease-in-out infinite;
    }}
    .lantern-halo {{
      animation: glowPulse 3.6s ease-in-out infinite;
    }}
    .samurai-group {{
      animation: soakBob 4.2s ease-in-out infinite;
    }}
    .tray-group {{
      animation: trayBob 5.0s ease-in-out infinite;
    }}
    .steam-1 {{ animation: steamRise 5.2s ease-in-out infinite; }}
    .steam-2 {{ animation: steamRise 6.0s ease-in-out 1.6s infinite; }}
    .steam-3 {{ animation: steamRise 5.6s ease-in-out 3.1s infinite; }}
    .steam-4 {{ animation: steamRise 6.4s ease-in-out 0.8s infinite; }}
    .star-a {{ animation: twinkle 3.2s ease-in-out infinite; }}
    .star-b {{ animation: twinkle 4.1s ease-in-out 1.1s infinite; }}
    .star-c {{ animation: twinkle 2.8s ease-in-out 0.5s infinite; }}
    .mote-1 {{ animation: snowDrift 9.5s linear infinite; }}
    .mote-2 {{ animation: snowDrift 11.2s linear 3.2s infinite; }}
    .mote-3 {{ animation: snowDrift 10.4s linear 6.4s infinite; }}
    .ripple-a {{ animation: rippleSlide 4.6s ease-in-out infinite; }}
    .ripple-b {{ animation: rippleSlide 5.4s ease-in-out 1.8s infinite; }}
    .spout-a {{ animation: spoutToggleA 0.5s steps(1) infinite; }}
    .spout-b {{ animation: spoutToggleB 0.5s steps(1) infinite; }}
    .msg-1 {{ animation: bubbleCycle1 12s ease-in-out infinite; }}
    .msg-2 {{ animation: bubbleCycle2 12s ease-in-out infinite; }}
    .msg-3 {{ animation: bubbleCycle3 12s ease-in-out infinite; }}
    .status-dot {{ animation: dotPulse 2.8s ease-in-out infinite; }}
  </style>

  <!-- Outer Card Frame -->
  <rect x="1" y="1" width="838" height="298" rx="14" fill="url(#card-bg)" stroke="#2c261d" stroke-width="1.5"/>
  <rect x="5" y="5" width="830" height="290" rx="11" fill="none" stroke="#e6b95c" stroke-opacity="0.22" stroke-width="1"/>

  <!-- Subtle Edo Gold Corner Ornaments -->
  <path d="M 10 20 L 10 10 L 20 10" fill="none" stroke="#e6b95c" stroke-opacity="0.65" stroke-width="1.5"/>
  <path d="M 820 10 L 830 10 L 830 20" fill="none" stroke="#e6b95c" stroke-opacity="0.65" stroke-width="1.5"/>
  <path d="M 10 280 L 10 290 L 20 290" fill="none" stroke="#e6b95c" stroke-opacity="0.65" stroke-width="1.5"/>
  <path d="M 820 290 L 830 290 L 830 280" fill="none" stroke="#e6b95c" stroke-opacity="0.65" stroke-width="1.5"/>

  <!-- Top Header Bar -->
  <circle class="status-dot" cx="26" cy="21" r="4" fill="{stats["status_dot"]}"/>
  <text class="mono" x="38" y="25" font-size="11.5" font-weight="700" letter-spacing="1.6" fill="#e6b95c">EDO ONSEN · 温泉</text>
  <text class="mono" x="822" y="25" text-anchor="end" font-size="11" fill="#8f8575">github.com/{html.escape(stats["login"])}</text>
  <line x1="14" y1="35" x2="826" y2="35" stroke="#28231b" stroke-width="1"/>

  <!-- Vertical Pane Divider -->
  <line x1="464" y1="46" x2="464" y2="286" stroke="#262119" stroke-width="1"/>

  <!-- ==================== LEFT PANE: EDO ONSEN PIXEL SCENE ==================== -->
  <g clip-path="url(#scene-clip)">
    <!-- Crisp Pixel Background, Fuji, Fence, Bathhouse, Stones, Water -->
    <g shape-rendering="crispEdges">
      {layers["bg"]}
    </g>

    <!-- Soft Atmospheric Glows (Moon, Shoji Window, Lantern) -->
    <circle cx="384" cy="70" r="38" fill="url(#moon-glow)"/>
    <ellipse cx="82" cy="154" rx="64" ry="44" fill="url(#shoji-glow)"/>
    <circle class="lantern-halo" cx="176" cy="136" r="56" fill="url(#lantern-glow)"/>

    <!-- Twinkling Pixel Stars -->
    <g shape-rendering="crispEdges">
      {stars_svg}
    </g>

    <!-- Swaying Crimson Chōchin Paper Lantern -->
    <g class="lantern-group" shape-rendering="crispEdges">
      {layers["lantern"]}
    </g>

    <!-- Animated Bamboo Kakehi Water Stream -->
    <g class="spout-a" shape-rendering="crispEdges">
      {layers["spout_a"]}
    </g>
    <g class="spout-b" shape-rendering="crispEdges">
      {layers["spout_b"]}
    </g>

    <!-- Animated Water Ripples -->
    <g shape-rendering="crispEdges">
      <rect class="ripple-a" x="128" y="232" width="28" height="3" fill="#468596" opacity="0.6"/>
      <rect class="ripple-b" x="218" y="256" width="36" height="3" fill="#468596" opacity="0.55"/>
      <rect class="ripple-a" x="318" y="238" width="24" height="3" fill="#5aa1b3" opacity="0.5"/>
      <rect class="ripple-b" x="166" y="268" width="22" height="3" fill="#3a7485" opacity="0.55"/>
    </g>

    <!-- Soaking Ronin / Samurai with Tenugui Towel -->
    <g class="samurai-group" shape-rendering="crispEdges">
      {layers["samurai"]}
    </g>

    <!-- Floating Sake Tray -->
    <g class="tray-group" shape-rendering="crispEdges">
      {layers["tray"]}
    </g>

    <!-- Rising Translucent Steam Wisps -->
    <g>
      <path class="steam-1" d="M 184 226 C 178 214, 192 204, 186 190 C 181 180, 192 172, 188 164" fill="none" stroke="url(#steam-grad)" stroke-width="6" stroke-linecap="round"/>
      <path class="steam-2" d="M 278 228 C 284 214, 270 202, 278 188 C 284 176, 274 166, 280 158" fill="none" stroke="url(#steam-grad)" stroke-width="6" stroke-linecap="round"/>
      <path class="steam-3" d="M 342 224 C 336 212, 348 202, 342 190 C 338 180, 348 172, 344 164" fill="none" stroke="url(#steam-grad)" stroke-width="5" stroke-linecap="round"/>
      <path class="steam-4" d="M 232 216 C 226 204, 238 194, 232 182" fill="none" stroke="url(#steam-grad)" stroke-width="5" stroke-linecap="round"/>
    </g>

    <!-- Drifting Winter Snow / Warm Night Motes -->
    <g shape-rendering="crispEdges">
      {motes_svg}
    </g>

    <!-- Seamless Pixel Speech Bubble above Samurai -->
    <g>
      <path d="M 197 54 L 342 54 Q 348 54 348 60 L 348 88 Q 348 94 342 94 L 247 94 L 241 102 L 236 94 L 197 94 Q 191 94 191 88 L 191 60 Q 191 54 197 54 Z" fill="#10141f" fill-opacity="0.92" stroke="#e6b95c" stroke-opacity="0.75" stroke-width="1.2" stroke-linejoin="round"/>
      <text class="mono" x="203" y="70" font-size="10.5" font-weight="700" fill="#e6b95c">hi, i'm noble</text>
      <text class="mono msg-1" x="203" y="85" font-size="10" fill="#e8e2d5">sovereign local ai</text>
      <text class="mono msg-2" x="203" y="85" font-size="10" fill="#e8e2d5">lean c/c++ · linux</text>
      <text class="mono msg-3" x="203" y="85" font-size="10" fill="#e8e2d5">soaking &amp; shipping</text>
    </g>
  </g>
  <!-- Crisp border around scene viewport -->
  <rect x="14" y="44" width="436" height="244" rx="8" fill="none" stroke="#30291e" stroke-width="1.2"/>

  <!-- ==================== RIGHT PANE: LIVE STATS PANEL ==================== -->
  <g>
    <!-- Crimson Hanko Seal Stamp + Panel Heading -->
    <rect x="482" y="50" width="24" height="24" rx="4" fill="#b83232" stroke="#e6b95c" stroke-opacity="0.45" stroke-width="1"/>
    <text x="494" y="67" text-anchor="middle" font-size="14" font-weight="700" fill="#f7efe0" font-family="serif">湯</text>
    <text class="mono" x="515" y="61" font-size="12.5" font-weight="700" letter-spacing="1.4" fill="#e6b95c">ONSEN LOG</text>
    <text class="mono" x="515" y="73" font-size="9.5" fill="#7c756a">auto-steeped daily via github actions</text>
    <line x1="482" y1="84" x2="818" y2="84" stroke="#28231b" stroke-width="1"/>

    <!-- Stat Rows -->
    <text class="mono" x="482" y="109" font-size="11.5" fill="#8f8575">MOOD</text>
    <text class="mono" x="588" y="109" font-size="12.5" font-weight="700" fill="{stats["mood_color"]}">{html.escape(stats["mood"])}</text>

    <text class="mono" x="482" y="137" font-size="11.5" fill="#8f8575">THIS WEEK</text>
    <text class="mono" x="588" y="137" font-size="12.5" font-weight="700" fill="#f4ede0">{week_str} <tspan font-weight="400" font-size="11" fill="#998f80">contributions</tspan></text>

    <text class="mono" x="482" y="165" font-size="11.5" fill="#8f8575">STREAK</text>
    <text class="mono" x="588" y="165" font-size="12.5" font-weight="700" fill="#e6b95c">{streak_str}</text>

    <text class="mono" x="482" y="193" font-size="11.5" fill="#8f8575">LAST YEAR</text>
    <text class="mono" x="588" y="193" font-size="12.5" font-weight="700" fill="#f4ede0">{year_str} <tspan font-weight="400" font-size="11" fill="#998f80">contributions</tspan></text>

    <!-- Water Temp Meter -->
    <text class="mono" x="482" y="220" font-size="11" fill="#8f8575">WATER TEMP</text>
    <text class="mono" x="814" y="220" text-anchor="end" font-size="12" font-weight="700" fill="#f08a4b">{temp_str}</text>
    {meter_svg}

    <!-- Subtle Divider & Witty Footer -->
    <line x1="482" y1="252" x2="818" y2="252" stroke="#28231b" stroke-width="1"/>
    <text class="mono" x="482" y="269" font-size="10.5" fill="#998f80">hot water for fresh commits</text>
    <text class="mono" x="482" y="284" font-size="10.5" fill="#6f675c">no commits, the bath cools</text>
  </g>
</svg>
'''


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Edo Onsen GitHub profile SVG.")
    parser.add_argument("--output", default="assets/onsen.svg", help="Output SVG path")
    parser.add_argument("--username", default=USERNAME, help="GitHub username")
    parser.add_argument("--from-json", default=None, help="Optional cached user JSON file (for offline testing)")
    args = parser.parse_args()

    if args.from_json:
        user = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
    else:
        token = get_token()
        user = fetch_github_user(args.username, token)

    stats = compute_stats(user)
    svg = build_svg(stats)

    ET.fromstring(svg)  # Verify strict XML well-formedness before writing
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")

    print(
        f"Generated {out_path} ({len(svg)} bytes) — "
        f"week={stats['week_contribs']}, streak={stats['streak']}d, "
        f"year={stats['total_year']}, mood={stats['mood']!r}, temp={stats['temp_c']}C"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
