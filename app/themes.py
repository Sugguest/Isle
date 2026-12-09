"""Пресеты тем оформления: палитры, узоры, декор, эффекты."""


def PL(pid, op=30, sc=100, col="", anim=False, dx=0, dy=0):
    return {"id": pid, "opacity": op, "scale": sc, "color": col, "anim": anim, "dx": dx, "dy": dy}


def DC(did, corner, sc=100, op=90, col=""):
    return {"id": did, "corner": corner, "scale": sc, "opacity": op, "color": col}


def _t(name, desc, dark, bg, text, accent, good, grad, pats, decor, fall=("none", 0), caps=False, **opts):
    return dict(name=name, desc=desc, dark=dark, bg1=bg[0], bg2=bg[1], bg3=bg[2], bg4=bg[3],
                text=text[0], head=text[1], muted=text[2], accent=accent, good=good, grad=grad,
                pats=pats, decor=decor, fall=fall[0], fall_amount=fall[1], caps=caps, opts=opts)


THEMES = {
    "discord": _t("Discord", "Классика: тёмный и спокойный", True,
                  ("#313338", "#2b2d31", "#1e1f22", "#111214"), ("#dbdee1", "#f2f3f5", "#949ba4"),
                  "#5865F2", "#23a55a", None, [], [], ("snow", 50), True),
    "halloween": _t("Halloween", "Паутина, тыквы и летучие мыши", True,
                    ("#1a1022", "#221430", "#120a19", "#0b0610"), ("#e9ddf3", "#fff2e4", "#a48cbc"),
                    "#ff7a1a", "#8bd450", ["#32104a", "#14071c", "#3a0a1a"],
                    [PL("bats", 20, 120), PL("dots", 8, 80)],
                    [DC("cobweb", "tl", 130, 70), DC("cobweb", "tr", 100, 55), DC("pumpkin", "br", 120, 95), DC("bats", "tr", 110, 80)],
                    ("embers", 35), False, radius=10, glow=55),
    "summer": _t("Summer", "Солнце, волны и тропики", False,
                 ("#fff7e2", "#ffffff", "#e3f6f8", "#cfeef3"), ("#2c4d60", "#12394d", "#5f8396"),
                 "#00a6c4", "#1fbf8f", ["#bdeaf5", "#fff1bd", "#ffe2a0"],
                 [PL("waves", 28, 100, "#1e9ec2"), PL("dots", 9, 90, "#f5b52e")],
                 [DC("sun", "tr", 150, 95), DC("cloud", "tl", 120, 85), DC("waves", "bottom", 90, 80), DC("palm", "bl", 150, 75)],
                 ("bubbles", 30), False, radius=14, panel_alpha=88, shadow=40),
    "autumn": _t("Autumn", "Тёплые листья и золото", True,
                 ("#2a1b14", "#33221a", "#1c110c", "#120a07"), ("#ecd9c4", "#fff1de", "#b39a82"),
                 "#e8832a", "#c9a227", ["#4a2512", "#26110a", "#3b1a10"],
                 [PL("leaves", 22, 120)], [DC("branch_a", "tr", 190, 90), DC("leaves", "bl", 130, 85)],
                 ("leaves", 35), False, radius=10),
    "spring": _t("Spring", "Пастель, цветы и лепестки", False,
                 ("#f6fbf1", "#ffffff", "#e8f4e1", "#d9ebd0"), ("#3e5846", "#2a4333", "#7b9984"),
                 "#e0608f", "#5bbf7a", ["#e3f4dc", "#fde6ef", "#dff0fb"],
                 [PL("petals", 24, 110, "#e98db0"), PL("dots", 7, 90, "#8fcf9c")],
                 [DC("branch_s", "tl", 200, 90), DC("flower", "br", 160, 90)],
                 ("petals", 30), False, radius=14, panel_alpha=90, shadow=35),
    "cyberpunk": _t("Cyberpunk", "Неон, сетка и HUD", True,
                    ("#0d0b1a", "#120f26", "#08060f", "#04030a"), ("#d7e4ff", "#f0f6ff", "#7f8fc4"),
                    "#00f0ff", "#39ff88", ["#1c0540", "#050a24", "#0a1d3d"],
                    [PL("grid", 22), PL("circuit", 18), PL("scan", 12)],
                    [DC("hud", "tl", 170, 90), DC("hud", "br", 170, 90)], ("matrix", 22), False,
                    radius=2, border=1, glow=70, mode="advanced"),
    "midnight": _t("Midnight", "Глубокая синяя ночь", True,
                   ("#0e1424", "#131b30", "#0a0f1c", "#060a14"), ("#cfd8ee", "#eef2ff", "#7f8db0"),
                   "#6ea8ff", "#4cd6a0", ["#16254f", "#070b18"], [PL("stars", 26)], [DC("stars", "tr", 160, 85)],
                   ("none", 0), False, radius=10),
    "minimal": _t("Minimalist", "Чисто и без украшений", False,
                  ("#f5f5f6", "#ffffff", "#ebebed", "#dcdce0"), ("#2b2b30", "#111114", "#76767f"),
                  "#3a3a44", "#2e9d62", None, [], [], ("none", 0), False, radius=6, shadow=15, glow=0, border=1, panel_alpha=100),
    "glass": _t("Glassmorphism", "Стеклянные панели на градиенте", True,
                ("#1b2336", "#222c44", "#131a2a", "#0b1019"), ("#e6ecff", "#ffffff", "#9fb0d8"),
                "#7aa2ff", "#59d9a5", ["#43307a", "#1a4a7a", "#0b1630"], [PL("triangles", 10, 160)], [],
                ("none", 0), False, radius=16, panel_alpha=48, glow=45, border=1),
    "retro": _t("Retro", "Закат 80-х: пурпур и розовый", True,
                ("#2b1b3d", "#35244b", "#1f1230", "#150a22"), ("#ffe6c7", "#fff6e6", "#c9a2d6"),
                "#ff6ec7", "#2ee6d6", ["#ff7a59", "#7a2a8a", "#2a1450"],
                [PL("stripes", 14), PL("scan", 12)], [DC("sun", "br", 170, 80)], ("none", 0), False,
                radius=2, border=2, glow=40),
    "mono": _t("Monochrome", "Оттенки серого", True,
               ("#161616", "#1c1c1c", "#0f0f0f", "#080808"), ("#d0d0d0", "#f2f2f2", "#8a8a8a"),
               "#e6e6e6", "#bdbdbd", None, [PL("noise", 18)], [], ("none", 0), False, radius=4, glow=0, shadow=20),
    "winter": _t("Winter", "Снег и ледяной синий", True,
                 ("#14202e", "#1a2a3c", "#0e1722", "#08101a"), ("#d9e8f5", "#f2f9ff", "#8fb0c8"),
                 "#6fc3ff", "#7fe0c0", ["#1d3a57", "#0a1520"], [PL("snowflakes", 18, 110)],
                 [DC("snowflake", "tr", 150, 85), DC("snowflake", "bl", 110, 70)], ("snow", 60), True, radius=10),
}
ORDER = ["discord", "winter", "halloween", "autumn", "spring", "summer", "cyberpunk", "midnight", "minimal",
         "glass", "retro", "mono"]

# сезонная автотема по месяцу
SEASON = {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring", 5: "spring", 6: "summer", 7: "summer",
          8: "summer", 9: "autumn", 10: "halloween", 11: "autumn"}
