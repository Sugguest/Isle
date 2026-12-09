"""Библиотека узоров (бесшовные плитки) и декоративных элементов — всё рисуется векторно, без картинок."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF,
                           QRadialGradient)

LEAF_COLORS = ["#e8832a", "#c8451e", "#d9a521", "#9b2d1f", "#b36a1d"]


def _qc(c, a=None):
    q = QColor(c)
    if a is not None:
        q.setAlphaF(a)
    return q


# ===================================================================== одиночные фигуры
def shape_bat(qp, s, col=None):
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor("#0c0612"))
    P = lambda x, y: (x * s, y * s)
    for sx in (1, -1):
        qp.save()
        qp.scale(sx, 1)
        w = QPainterPath()
        w.moveTo(*P(.06, -.04))
        w.cubicTo(*P(.2, -.34), *P(.5, -.36), *P(.52, -.12))
        w.quadTo(*P(.44, 0), *P(.40, .10))
        w.quadTo(*P(.32, .0), *P(.26, .14))
        w.quadTo(*P(.17, .02), *P(.10, .20))
        w.lineTo(*P(.06, .04))
        w.closeSubpath()
        qp.drawPath(w)
        qp.drawPolygon(QPolygonF([QPointF(.03 * s, -.1 * s), QPointF(.1 * s, -.24 * s), QPointF(.11 * s, -.08 * s)]))
        qp.restore()
    qp.drawEllipse(QPointF(0, .03 * s), .095 * s, .15 * s)


def shape_pumpkin(qp, s, col=None):
    qp.setPen(Qt.NoPen)
    body, dark, stem, face = (col or QColor("#ff8a1f")), (col or QColor("#d9560a")), (col or QColor("#3d6b2a")), QColor("#ffd25a")
    for dx, c in ((-.2, dark), (.2, dark), (0, body)):
        qp.setBrush(c)
        qp.drawEllipse(QPointF(dx * s, 0), .27 * s, .31 * s)
    qp.setBrush(stem)
    qp.drawRoundedRect(QRectF(-.05 * s, -.44 * s, .1 * s, .15 * s), .03 * s, .03 * s)
    if col is None:
        qp.setBrush(face)
        qp.drawPolygon(QPolygonF([QPointF(x * s, y * s) for x, y in ((-.2, -.06), (-.07, -.06), (-.135, -.19))]))
        qp.drawPolygon(QPolygonF([QPointF(x * s, y * s) for x, y in ((.2, -.06), (.07, -.06), (.135, -.19))]))
        qp.drawPolygon(QPolygonF([QPointF(x * s, y * s) for x, y in (
            (-.22, .08), (-.12, .15), (-.06, .09), (0, .17), (.06, .09), (.12, .15), (.22, .08), (.14, .24), (-.14, .24))]))


def shape_cobweb(qp, s, col=None):
    """Паутина из верхнего левого угла."""
    qp.setPen(QPen(col or QColor(235, 225, 245), max(1.0, s * .008)))
    qp.setBrush(Qt.NoBrush)
    n = 6
    ang = [i * (math.pi / 2) / n for i in range(n + 1)]
    for a in ang:
        qp.drawLine(QPointF(0, 0), QPointF(math.cos(a) * s, math.sin(a) * s))
    for k in range(1, 6):
        r = s * k / 5.4
        path = QPainterPath(QPointF(r, 0))
        for i in range(n):
            am, a1 = (ang[i] + ang[i + 1]) / 2, ang[i + 1]
            path.quadTo(QPointF(math.cos(am) * r * .86, math.sin(am) * r * .86), QPointF(math.cos(a1) * r, math.sin(a1) * r))
        qp.drawPath(path)


def shape_leaf(qp, s, col=None, fill="#e8832a"):
    p = QPainterPath()
    p.moveTo(0, -s / 2)
    p.cubicTo(s * .55, -s * .25, s * .45, s * .3, 0, s / 2)
    p.cubicTo(-s * .45, s * .3, -s * .55, -s * .25, 0, -s / 2)
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor(fill))
    qp.drawPath(p)
    qp.setPen(QPen(QColor(0, 0, 0, 70), max(.8, s * .03)))
    qp.drawLine(QPointF(0, -s * .45), QPointF(0, s * .5))


def shape_petal(qp, s, col=None):
    p = QPainterPath()
    p.moveTo(0, -s / 2)
    p.cubicTo(s * .5, -s * .3, s * .35, s * .4, 0, s / 2)
    p.cubicTo(-s * .35, s * .4, -s * .5, -s * .3, 0, -s / 2)
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor("#f7a6c4"))
    qp.drawPath(p)


def _bez(p0, p1, p2, p3, t):
    u = 1 - t
    return QPointF(u**3 * p0.x() + 3 * u * u * t * p1.x() + 3 * u * t * t * p2.x() + t**3 * p3.x(),
                   u**3 * p0.y() + 3 * u * u * t * p1.y() + 3 * u * t * t * p2.y() + t**3 * p3.y())


def shape_branch(qp, s, col=None, spring=False):
    """Ветвь из верхнего левого угла к правому нижнему."""
    p0, p1, p2, p3 = QPointF(0, .05 * s), QPointF(.3 * s, 0), QPointF(.6 * s, .25 * s), QPointF(.92 * s, .6 * s)
    path = QPainterPath(p0)
    path.cubicTo(p1, p2, p3)
    qp.setPen(QPen(col or QColor("#6b4423"), max(2.0, s * .022), Qt.SolidLine, Qt.RoundCap))
    qp.setBrush(Qt.NoBrush)
    qp.drawPath(path)
    rnd = random.Random(5)
    for i, t in enumerate((.14, .27, .4, .53, .66, .8, .92)):
        pt = _bez(p0, p1, p2, p3, t)
        for side in (-1, 1):
            if i % 2 and side == 1:
                continue
            qp.save()
            qp.translate(pt)
            qp.rotate(35 * side + 90 + rnd.uniform(-15, 15))
            qp.translate(0, -s * .07)
            if spring:
                if (i + side) % 3 == 0:
                    shape_flower(qp, s * .12, col)
                else:
                    shape_leaf(qp, s * .13, col, "#7cc47a")
            else:
                shape_leaf(qp, s * .14, col, LEAF_COLORS[(i + side) % 5])
            qp.restore()


def shape_flower(qp, s, col=None):
    qp.setPen(Qt.NoPen)
    for i in range(5):
        qp.save()
        qp.rotate(i * 72)
        qp.setBrush(col or QColor("#f9b4cf"))
        qp.drawEllipse(QPointF(0, -.26 * s), .15 * s, .24 * s)
        qp.restore()
    qp.setBrush(col or QColor("#ffd54a"))
    qp.drawEllipse(QPointF(0, 0), .1 * s, .1 * s)


def shape_sun(qp, s, col=None):
    """Солнце с центром в точке (0,0)."""
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor(255, 213, 74, 150))
    for i in range(16):
        qp.save()
        qp.rotate(i * 22.5)
        qp.drawPolygon(QPolygonF([QPointF(-.04 * s, -.5 * s), QPointF(.04 * s, -.5 * s), QPointF(0, -.78 * s)]))
        qp.restore()
    g = QRadialGradient(QPointF(0, 0), .44 * s)
    g.setColorAt(0, QColor("#fff3a8") if col is None else col)
    g.setColorAt(1, QColor("#ffb52e") if col is None else col)
    qp.setBrush(QBrush(g))
    qp.drawEllipse(QPointF(0, 0), .44 * s, .44 * s)


def shape_cloud(qp, s, col=None):
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor(255, 255, 255, 215))
    for x, y, r in ((.25, .15, .17), (.45, .06, .23), (.66, .15, .18), (.37, .2, .17), (.55, .2, .16)):
        qp.drawEllipse(QPointF(x * s, y * s), r * s, r * s)
    qp.drawRoundedRect(QRectF(.1 * s, .18 * s, .72 * s, .17 * s), .08 * s, .08 * s)


def shape_palm(qp, s, col=None):
    """Пальмовый лист из верхнего левого угла."""
    for k, ang in enumerate((8, 24, 40, 56, 72)):
        a = math.radians(ang)
        L = s * (1.0 - .04 * k)
        end = QPointF(math.cos(a) * L, math.sin(a) * L)
        ctrl = QPointF(math.cos(a) * L * .55, math.sin(a) * L * .25)
        qp.setPen(QPen(col or QColor("#16803d"), max(1.5, s * .014), Qt.SolidLine, Qt.RoundCap))
        qp.setBrush(Qt.NoBrush)
        pth = QPainterPath(QPointF(0, 0))
        pth.quadTo(ctrl, end)
        qp.drawPath(pth)
        for t in [i / 9 for i in range(2, 10)]:
            u = 1 - t
            pt = QPointF(2 * u * t * ctrl.x() + t * t * end.x(), 2 * u * t * ctrl.y() + t * t * end.y())
            tang = math.degrees(math.atan2(2 * u * (ctrl.y()) + 2 * t * (end.y() - ctrl.y()),
                                           2 * u * (ctrl.x()) + 2 * t * (end.x() - ctrl.x())))
            for side in (-1, 1):
                qp.save()
                qp.translate(pt)
                qp.rotate(tang + 62 * side)
                qp.translate(0, -s * .06)
                shape_leaf(qp, s * .15 * (1 - t * .4), col, "#1f9d55" if (k + side) % 2 else "#2bb35f")
                qp.restore()


def shape_waves(qp, w, h, col=None):
    for i, (c, a) in enumerate((("#7fd6e6", .55), ("#2bb3d3", .6), ("#0f86b3", .7))):
        base = h * (.45 + .2 * i)
        p = QPainterPath(QPointF(0, h))
        x = 0.0
        while x <= w + 6:
            p.lineTo(x, base + math.sin(x / w * math.pi * (5 + i) + i * 1.3) * h * .09)
            x += 6
        p.lineTo(w, h)
        p.closeSubpath()
        qp.setPen(Qt.NoPen)
        qp.setBrush(col or _qc(c, a))
        qp.drawPath(p)


def shape_snowflake(qp, s, col=None):
    qp.setPen(QPen(col or QColor(235, 245, 255, 230), max(1.0, s * .03), Qt.SolidLine, Qt.RoundCap))
    for i in range(6):
        qp.save()
        qp.rotate(i * 60)
        qp.drawLine(QPointF(0, 0), QPointF(0, -s * .5))
        for r in (.22, .35):
            for sd in (-1, 1):
                qp.drawLine(QPointF(0, -s * r), QPointF(sd * s * .12, -s * (r + .1)))
        qp.restore()


def shape_star(qp, s, col=None):
    qp.setPen(Qt.NoPen)
    qp.setBrush(col or QColor(255, 255, 255, 230))
    pts = ((0, -.5), (.09, -.09), (.5, 0), (.09, .09), (0, .5), (-.09, .09), (-.5, 0), (-.09, -.09))
    qp.drawPolygon(QPolygonF([QPointF(x * s, y * s) for x, y in pts]))


def shape_hud(qp, s, col=None):
    """HUD-уголок из верхнего левого угла."""
    c = col or QColor("#00f0ff")
    w = max(1.5, s * .014)
    qp.setPen(QPen(c, w, Qt.SolidLine, Qt.SquareCap))
    qp.setBrush(Qt.NoBrush)
    m = w
    qp.drawPolyline(QPolygonF([QPointF(m, s * .62), QPointF(m, m), QPointF(s * .62, m)]))
    o = s * .09
    qp.setPen(QPen(_qc(c, .6), w * .7))
    qp.drawPolyline(QPolygonF([QPointF(o, s * .3), QPointF(o, o), QPointF(s * .3, o)]))
    qp.setPen(Qt.NoPen)
    qp.setBrush(c)
    qp.drawRect(QRectF(s * .66, 0, s * .05, w * 1.6))
    qp.drawRect(QRectF(0, s * .66, w * 1.6, s * .05))
    qp.setPen(QPen(_qc(c, .5), w * .6))
    for i in range(1, 8):
        qp.drawLine(QPointF(s * .12 + i * s * .06, m), QPointF(s * .12 + i * s * .06, m + (s * .03 if i % 2 else s * .05)))


# ===================================================================== библиотека декора
def _d_bats(qp, s, col):
    for x, y, k, a in ((.3, .3, .5, -12), (.68, .18, .34, 10), (.52, .58, .26, -20)):
        qp.save(); qp.translate(x * s, y * s); qp.rotate(a); shape_bat(qp, s * k, col); qp.restore()


def _d_pumpkin(qp, s, col):
    qp.save(); qp.translate(.5 * s, .56 * s); shape_pumpkin(qp, s * .78, col); qp.restore()
    qp.save(); qp.translate(.14 * s, .8 * s); shape_pumpkin(qp, s * .34, col); qp.restore()


def _d_leaves(qp, s, col):
    for i, (x, y, k, a) in enumerate(((.25, .25, .26, 30), (.6, .2, .22, -40), (.45, .55, .3, 70), (.8, .6, .2, 10), (.2, .75, .22, -60))):
        qp.save(); qp.translate(x * s, y * s); qp.rotate(a); shape_leaf(qp, s * k, col, LEAF_COLORS[i % 5]); qp.restore()


def _d_flower(qp, s, col):
    qp.save(); qp.translate(.35 * s, .4 * s); shape_flower(qp, s * .55, col); qp.restore()
    qp.save(); qp.translate(.72 * s, .7 * s); qp.rotate(20); shape_flower(qp, s * .34, col); qp.restore()
    for x, y, a in ((.12, .72, -30), (.55, .85, 40), (.85, .38, 70)):
        qp.save(); qp.translate(x * s, y * s); qp.rotate(a); shape_leaf(qp, s * .2, col, "#7cc47a"); qp.restore()


def _d_cloud(qp, s, col):
    qp.save(); shape_cloud(qp, s, col); qp.restore()
    qp.save(); qp.translate(.35 * s, .38 * s); shape_cloud(qp, s * .6, col); qp.restore()


def _d_snow(qp, s, col):
    for x, y, k in ((.3, .3, .5), (.7, .55, .34), (.28, .78, .24)):
        qp.save(); qp.translate(x * s, y * s); shape_snowflake(qp, s * k, col); qp.restore()


def _d_stars(qp, s, col):
    for x, y, k in ((.3, .3, .26), (.65, .2, .16), (.55, .6, .2), (.2, .7, .12), (.85, .5, .1)):
        qp.save(); qp.translate(x * s, y * s); shape_star(qp, s * k, col); qp.restore()


DECOR = {
    "cobweb": ("Паутина", "corner", shape_cobweb), "pumpkin": ("Тыквы", "corner", _d_pumpkin),
    "bats": ("Летучие мыши", "corner", _d_bats), "leaves": ("Осенние листья", "corner", _d_leaves),
    "branch_a": ("Осенняя ветвь", "corner", lambda qp, s, c: shape_branch(qp, s, c, False)),
    "branch_s": ("Цветущая ветвь", "corner", lambda qp, s, c: shape_branch(qp, s, c, True)),
    "flower": ("Цветы", "corner", _d_flower), "sun": ("Солнце", "corner", shape_sun),
    "cloud": ("Облака", "corner", _d_cloud), "palm": ("Пальмовый лист", "corner", shape_palm),
    "waves": ("Волны (полоса)", "strip", None), "snowflake": ("Снежинки", "corner", _d_snow),
    "stars": ("Звёзды", "corner", _d_stars), "hud": ("HUD-рамка", "corner", shape_hud),
}
CORNERS = [("tl", "Верх слева"), ("tr", "Верх справа"), ("bl", "Низ слева"), ("br", "Низ справа"), ("bottom", "Полоса снизу")]


def render_decor(did, size, tint=None, width=0) -> QPixmap:
    """Рисует декор в QPixmap size×size (для corner) в ориентации «верх слева»; strip — width×size."""
    label, kind, fn = DECOR[did]
    col = QColor(tint) if tint else None
    w = int(width or size)
    pm = QPixmap(w, int(size))
    pm.fill(Qt.transparent)
    qp = QPainter(pm)
    qp.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    if kind == "strip":
        shape_waves(qp, w, size, col)
    else:
        fn(qp, size, col)
    qp.end()
    return pm


# ===================================================================== бесшовные узоры
def _scatter(qp, T, n, fn, smin, smax, seed, rot=True, col=None):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y, s = rnd.uniform(0, T), rnd.uniform(0, T), rnd.uniform(smin, smax)
        a = rnd.uniform(0, 360) if rot else 0
        for dx in (-T, 0, T):
            for dy in (-T, 0, T):
                px, py = x + dx, y + dy
                if -s < px < T + s and -s < py < T + s:
                    qp.save(); qp.translate(px, py); qp.rotate(a); fn(qp, s, col); qp.restore()


def _tile_grid(qp, T, c):
    qp.setPen(QPen(c, 1))
    for i in range(5):
        v = i * T / 5
        qp.drawLine(QPointF(v, 0), QPointF(v, T)); qp.drawLine(QPointF(0, v), QPointF(T, v))


def _tile_dots(qp, T, c):
    qp.setPen(Qt.NoPen); qp.setBrush(c)
    for i in range(6):
        for j in range(6):
            qp.drawEllipse(QPointF(i * T / 6 + T / 12, j * T / 6 + T / 12), 1.8, 1.8)


def _tile_diamonds(qp, T, c):
    qp.setPen(QPen(c, 1))
    sp = T / 5
    for k in range(-6, 7):
        qp.drawLine(QPointF(k * sp, 0), QPointF(k * sp + T, T)); qp.drawLine(QPointF(k * sp, T), QPointF(k * sp + T, 0))


def _tile_stripes(qp, T, c):
    qp.setPen(QPen(c, 2))
    sp = T / 6
    for k in range(-7, 8):
        qp.drawLine(QPointF(k * sp, 0), QPointF(k * sp + T, T))


def _tile_scan(qp, T, c):
    qp.setPen(QPen(c, 1))
    for y in range(0, T, 4):
        qp.drawLine(QPointF(0, y), QPointF(T, y))


def _tile_waves(qp, T, c):
    qp.setPen(QPen(c, 1.5)); qp.setBrush(Qt.NoBrush)
    for r in range(4):
        p = QPainterPath(QPointF(0, r * T / 4 + T / 8))
        for x in range(0, T + 4, 4):
            p.lineTo(x, r * T / 4 + T / 8 + math.sin(x / T * math.pi * 4) * T / 22)
        qp.drawPath(p)


def _tile_circuit(qp, T, c):
    rnd = random.Random(11)
    cell = T / 8
    qp.setPen(QPen(c, 1.4)); qp.setBrush(Qt.NoBrush)
    for _ in range(max(5, T // 26)):
        x, y = rnd.randrange(8) * cell, rnd.randrange(8) * cell
        pts = [QPointF(x, y)]
        for _ in range(rnd.randint(3, 6)):
            dx, dy = rnd.choice([(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)])
            L = rnd.randint(1, 2)
            x += dx * cell * L; y += dy * cell * L
            pts.append(QPointF(x, y))
        for ox in (-T, 0, T):
            for oy in (-T, 0, T):
                qp.save(); qp.translate(ox, oy)
                qp.drawPolyline(QPolygonF(pts))
                for q in (pts[0], pts[-1]):
                    qp.drawEllipse(q, cell * .12, cell * .12)
                qp.restore()


def _tile_noise(qp, T, c):
    rnd = random.Random(3)
    for _ in range(T * T // 22):
        cc = QColor(c); cc.setAlphaF(rnd.uniform(.2, 1))
        qp.setPen(cc); qp.drawPoint(QPointF(rnd.uniform(0, T), rnd.uniform(0, T)))


def _tile_triangles(qp, T, c):
    rnd = random.Random(7)
    n = 4
    cs = T / n
    qp.setPen(Qt.NoPen)
    for i in range(n):
        for j in range(n):
            x, y = i * cs, j * cs
            for tri in (((x, y), (x + cs, y), (x, y + cs)), ((x + cs, y), (x + cs, y + cs), (x, y + cs))):
                cc = QColor(c); cc.setAlphaF(rnd.uniform(.05, .8))
                qp.setBrush(cc)
                qp.drawPolygon(QPolygonF([QPointF(*p) for p in tri]))


def _tile_hex(qp, a, c):
    qp.setPen(QPen(c, 1.2)); qp.setBrush(Qt.NoBrush)
    h = math.sqrt(3) * a
    for cx, cy in ((0, 0), (1.5 * a, h / 2)):
        for ox in (-3 * a, 0, 3 * a):
            for oy in (-h, 0, h):
                pts = [QPointF(cx + ox + a * math.cos(math.radians(60 * k)), cy + oy + a * math.sin(math.radians(60 * k))) for k in range(6)]
                qp.drawPolygon(QPolygonF(pts))


PATTERNS = {
    "grid": "Сетка", "dots": "Точки", "diamonds": "Ромбы", "hex": "Соты", "stripes": "Диагональ", "scan": "Строки",
    "waves": "Волны", "circuit": "Схема", "noise": "Зерно", "triangles": "Грани", "stars": "Звёзды",
    "bats": "Летучие мыши", "leaves": "Листья", "petals": "Лепестки", "snowflakes": "Снежинки",
}
# направление дрейфа для анимации (px/с при скорости 100%)
DRIFT = {"leaves": (6, 14), "petals": (5, 12), "snowflakes": (3, 14), "waves": (14, 0), "bats": (14, 4), "scan": (0, 10)}


def make_tile(pid, scale, color) -> QPixmap:
    T = max(48, int(220 * scale / 100) // 4 * 4)
    w = h = T
    if pid == "hex":
        a = max(14.0, 40 * scale / 100)
        w, h = int(round(3 * a)), int(round(math.sqrt(3) * a))
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    qp = QPainter(pm)
    qp.setRenderHints(QPainter.Antialiasing)
    c = QColor(color)
    simple = {"grid": _tile_grid, "dots": _tile_dots, "diamonds": _tile_diamonds, "stripes": _tile_stripes,
              "scan": _tile_scan, "waves": _tile_waves, "circuit": _tile_circuit, "noise": _tile_noise,
              "triangles": _tile_triangles}
    if pid in simple:
        simple[pid](qp, T, c)
    elif pid == "hex":
        _tile_hex(qp, a, c)
    elif pid == "stars":
        _scatter(qp, T, T // 12, shape_star, 3, 9, 2, False, c)
    elif pid == "bats":
        _scatter(qp, T, max(2, T // 70), shape_bat, 22, 34, 4, False, c)
    elif pid == "leaves":
        _scatter(qp, T, max(3, T // 40), lambda q, s, cc: shape_leaf(q, s, cc), 14, 24, 6, True, c)
    elif pid == "petals":
        _scatter(qp, T, max(4, T // 28), shape_petal, 9, 16, 8, True, c)
    elif pid == "snowflakes":
        _scatter(qp, T, max(3, T // 40), shape_snowflake, 14, 26, 9, True, c)
    qp.end()
    return pm
