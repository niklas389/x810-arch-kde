// SPDX-License-Identifier: MIT
#include "lottie.h"
#include <QFile>
#include <QJsonDocument>
#include <QPainterPath>
#include <cmath>

using namespace Qt::StringLiterals;

namespace
{
double first(const QJsonValue &v)
{
    return v.isArray() ? v.toArray().at(0).toDouble() : v.toDouble();
}

// The key frame's bezier easing: progress at time x (both 0..1).
double ease(const QJsonObject &o, const QJsonObject &i, double x)
{
    const double x1 = first(o["x"_L1]), y1 = first(o["y"_L1]), x2 = first(i["x"_L1]), y2 = first(i["y"_L1]);
    const auto at = [](double t, double a, double b) {
        return 3 * (1 - t) * (1 - t) * t * a + 3 * (1 - t) * t * t * b + t * t * t;
    };
    double low = 0, high = 1;
    for (int n = 0; n < 24; ++n) {
        const double t = (low + high) / 2;
        (at(t, x1, x2) < x ? low : high) = t;
    }
    return at((low + high) / 2, y1, y2);
}

QJsonValue mix(const QJsonValue &a, const QJsonValue &b, double f)
{
    if (a.isObject()) {
        QJsonObject out = a.toObject();
        const QJsonObject other = b.toObject();
        for (auto it = out.begin(); it != out.end(); ++it) {
            if (it.key() != "c"_L1)
                it.value() = mix(it.value(), other[it.key()], f);
        }
        return out;
    }
    if (a.isArray()) {
        const QJsonArray from = a.toArray(), to = b.toArray();
        QJsonArray out;
        for (qsizetype n = 0; n < std::min(from.size(), to.size()); ++n)
            out.append(mix(from[n], to[n], f));
        return out;
    }
    return a.toDouble() + (b.toDouble() - a.toDouble()) * f;
}

// A property's value at a frame.
QJsonValue value(const QJsonValue &property, double frame)
{
    const QJsonValue k = property["k"_L1];
    const QJsonArray keys = k.toArray();
    if (keys.isEmpty() || !keys[0].isObject() || !keys[0].toObject().contains("t"_L1))
        return k;
    if (frame <= keys[0]["t"_L1].toDouble())
        return keys[0]["s"_L1];
    for (qsizetype n = 0; n + 1 < keys.size(); ++n) {
        const QJsonObject here = keys[n].toObject(), after = keys[n + 1].toObject();
        const double from = here["t"_L1].toDouble(), to = after["t"_L1].toDouble();
        if (frame < from || frame >= to)
            continue;
        const QJsonValue end = here.contains("e"_L1) ? here["e"_L1] : after["s"_L1];
        if (end.isUndefined() || here["h"_L1].toInt() == 1)
            return here["s"_L1];
        double x = (frame - from) / (to - from);
        if (here.contains("o"_L1) && here.contains("i"_L1))
            x = ease(here["o"_L1].toObject(), here["i"_L1].toObject(), x);
        return mix(here["s"_L1], end, x);
    }
    const QJsonObject last = keys.last().toObject();
    if (last.contains("s"_L1) || keys.size() < 2)
        return last["s"_L1];
    const QJsonObject before = keys[keys.size() - 2].toObject();
    return before.contains("e"_L1) ? before["e"_L1] : before["s"_L1];
}

double number(const QJsonValue &property, double frame, double fallback)
{
    return property.isUndefined() ? fallback : first(value(property, frame));
}

QPointF point(const QJsonValue &v)
{
    return {v[0].toDouble(), v[1].toDouble()};
}

QPointF pointOf(const QJsonValue &property, double frame, const QPointF &fallback)
{
    return property.isUndefined() ? fallback : point(value(property, frame));
}

double opacityOf(const QJsonObject &tr, double frame)
{
    return number(tr["o"_L1], frame, 100) / 100;
}

QTransform transformOf(const QJsonObject &tr, double frame)
{
    const QPointF p = pointOf(tr["p"_L1], frame, {0, 0}), a = pointOf(tr["a"_L1], frame, {0, 0}),
                  s = pointOf(tr["s"_L1], frame, {100, 100});
    QTransform t;
    t.translate(p.x(), p.y());
    t.rotate(number(tr["r"_L1], frame, 0));
    t.scale(s.x() / 100, s.y() / 100);
    t.translate(-a.x(), -a.y());
    return t;
}

QPainterPath pathOf(const QJsonObject &item, double frame)
{
    QPainterPath path;
    if (item["ty"_L1] == "rc"_L1) {
        const QPointF at = pointOf(item["p"_L1], frame, {0, 0}), size = pointOf(item["s"_L1], frame, {0, 0});
        const double r = std::min({number(item["r"_L1], frame, 0), size.x() / 2, size.y() / 2});
        path.addRoundedRect(QRectF(at.x() - size.x() / 2, at.y() - size.y() / 2, size.x(), size.y()), r, r);
        return path;
    }
    // One shape, in a list of its own where it is animated.
    QJsonValue shape = value(item["ks"_L1], frame);
    if (shape.isArray())
        shape = shape[0];
    const QJsonArray points = shape["v"_L1].toArray(), ins = shape["i"_L1].toArray(), outs = shape["o"_L1].toArray();
    if (points.isEmpty())
        return path;
    const bool closed = shape["c"_L1].toBool();
    path.moveTo(point(points[0]));
    for (qsizetype n = 0; n < points.size() - (closed ? 0 : 1); ++n) {
        const qsizetype to = (n + 1) % points.size();
        path.cubicTo(point(points[n]) + point(outs[n]), point(points[to]) + point(ins[to]), point(points[to]));
    }
    if (closed)
        path.closeSubpath();
    return path;
}

// The paths of the items; a fill or stroke beside a group holds for the
// group's paths too.
void addPaths(QPainterPath &out, const QJsonArray &items, qsizetype count, double frame, const QTransform &at)
{
    for (qsizetype n = 0; n < count; ++n) {
        const QJsonObject item = items[n].toObject();
        const QString type = item["ty"_L1].toString();
        if (type == "sh"_L1 || type == "rc"_L1) {
            out.addPath(at.map(pathOf(item, frame)));
        } else if (type == "gr"_L1 && !item["hd"_L1].toBool()) {
            const QJsonArray inner = item["it"_L1].toArray();
            QTransform t = at;
            for (const QJsonValue &i : inner) {
                if (i["ty"_L1] == "tr"_L1)
                    t = transformOf(i.toObject(), frame) * t;
            }
            addPaths(out, inner, inner.size(), frame, t);
        }
    }
}

// The part of a path between two fractions of its length.
QPainterPath trimmed(const QPainterPath &path, double start, double end)
{
    // Flattened at a size where the corners of the lines do not show.
    constexpr double fine = 16;
    const QList<QPolygonF> lines = path.toSubpathPolygons(QTransform::fromScale(fine, fine));
    double total = 0;
    for (const QPolygonF &line : lines) {
        for (qsizetype n = 1; n < line.size(); ++n)
            total += QLineF(line[n - 1], line[n]).length();
    }
    const double low = start * total, high = end * total;
    QPainterPath out;
    double at = 0;
    for (const QPolygonF &line : lines) {
        bool open = false;
        for (qsizetype n = 1; n < line.size(); ++n) {
            const QLineF piece(line[n - 1], line[n]);
            const double length = piece.length(), from = at;
            at += length;
            if (length <= 0 || at <= low || from >= high)
                continue;
            if (!open)
                out.moveTo(piece.pointAt(std::max(0.0, (low - from) / length)) / fine);
            open = true;
            out.lineTo(piece.pointAt(std::min(1.0, (high - from) / length)) / fine);
        }
    }
    return out;
}

void drawGroup(QPainter &p, const QJsonArray &items, double frame, double opacity, bool white, QJsonArray outerTrims)
{
    p.save();
    QJsonArray trims;
    for (const QJsonValue &item : items) {
        if (item["ty"_L1] == "tr"_L1) {
            opacity *= opacityOf(item.toObject(), frame);
            p.setTransform(transformOf(item.toObject(), frame), true);
        } else if (item["ty"_L1] == "tm"_L1) {
            trims.append(item);
        }
    }
    // A trim also holds for the paths of the groups beside it.
    for (const QJsonValue &trim : std::as_const(outerTrims))
        trims.append(trim);
    // Later items lie below earlier ones.
    for (qsizetype at = items.size() - 1; at >= 0; --at) {
        const QJsonObject item = items[at].toObject();
        const QString type = item["ty"_L1].toString();
        if (item["hd"_L1].toBool())
            continue;
        if (type == "gr"_L1) {
            drawGroup(p, item["it"_L1].toArray(), frame, opacity, white, trims);
        } else if (type == "fl"_L1 || type == "st"_L1) {
            QPainterPath path;
            addPaths(path, items, at, frame, {});
            for (const QJsonValue &trim : std::as_const(trims)) {
                const double s = number(trim["s"_L1], frame, 0) / 100, e = number(trim["e"_L1], frame, 100) / 100;
                path = trimmed(path, std::min(s, e), std::max(s, e));
            }
            path.setFillRule(Qt::WindingFill);
            QColor colour(Qt::white);
            if (!white) {
                const QJsonValue c = value(item["c"_L1], frame);
                colour = QColor::fromRgbF(c[0].toDouble(), c[1].toDouble(), c[2].toDouble());
            }
            colour.setAlphaF(std::clamp(opacity * number(item["o"_L1], frame, 100) / 100, 0.0, 1.0));
            if (type == "fl"_L1) {
                p.fillPath(path, colour);
                continue;
            }
            const double width = number(item["w"_L1], frame, 0);
            if (width <= 0)
                continue;
            const int cap = item["lc"_L1].toInt(), join = item["lj"_L1].toInt();
            p.strokePath(path, QPen(colour, width, Qt::SolidLine,
                                    cap == 2 ? Qt::RoundCap : cap == 3 ? Qt::SquareCap : Qt::FlatCap,
                                    join == 2 ? Qt::RoundJoin : join == 3 ? Qt::BevelJoin : Qt::SvgMiterJoin));
        }
    }
    p.restore();
}

bool drawable(const QJsonArray &items)
{
    for (const QJsonValue &item : items) {
        const QString type = item["ty"_L1].toString();
        if (type == "gr"_L1 ? !drawable(item["it"_L1].toArray())
                            : !QStringList{u"sh"_s, u"rc"_s, u"st"_s, u"fl"_s, u"tm"_s, u"tr"_s}.contains(type))
            return false;
    }
    return true;
}
}

std::optional<Lottie> Lottie::load(const QString &path)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly))
        return {};
    const QJsonObject data = QJsonDocument::fromJson(file.readAll()).object();
    Lottie out;
    out.width = data["w"_L1].toDouble();
    out.height = data["h"_L1].toDouble();
    out.m_first = data["ip"_L1].toDouble();
    out.m_last = data["op"_L1].toDouble();
    out.m_rate = data["fr"_L1].toDouble();
    out.m_layers = data["layers"_L1].toArray();
    if (out.width <= 0 || out.height <= 0 || out.m_rate <= 0 || out.m_last <= out.m_first || out.m_layers.isEmpty())
        return {};
    for (const QJsonValue &layer : std::as_const(out.m_layers)) {
        const QJsonObject o = layer.toObject();
        if (o["ty"_L1].toInt() != 4 || o.contains("masksProperties"_L1) || o.contains("tt"_L1) || o.contains("parent"_L1)
            || !drawable(o["shapes"_L1].toArray()))
            return {};
    }
    out.seconds = (out.m_last - out.m_first) / out.m_rate;
    return out;
}

void Lottie::draw(QPainter &p, double seconds) const
{
    const double frame = m_first + std::min(std::max(seconds, 0.0) * m_rate, m_last - m_first - 0.01);
    for (qsizetype n = m_layers.size() - 1; n >= 0; --n) {
        const QJsonObject layer = m_layers[n].toObject();
        const QString kind = layer["cl"_L1].toString();
        if (frame < layer["ip"_L1].toDouble() || frame >= layer["op"_L1].toDouble() || kind == "primary"_L1)
            continue;
        const QJsonObject at = layer["ks"_L1].toObject();
        const double opacity = opacityOf(at, frame);
        if (opacity <= 0)
            continue;
        p.save();
        p.setTransform(transformOf(at, frame), true);
        drawGroup(p, layer["shapes"_L1].toArray(), frame, opacity, kind == "onPrimary"_L1, {});
        p.restore();
    }
}
