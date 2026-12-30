// SPDX-License-Identifier: MIT
// Where the reader is on the screen, whatever its rotation and scale.
#pragma once
#include <QRectF>
#include <QSize>

// Quarter turns of the panel's picture, clockwise.  `rect` is in the panel's
// natural (upright) pixels, `panel` its size there.
inline QRectF rotateRect(const QRectF &r, const QSize &panel, int turns)
{
    switch (turns & 3) {
    case 1:
        return {r.y(), panel.width() - r.x() - r.width(), r.height(), r.width()};
    case 2:
        return {panel.width() - r.x() - r.width(), panel.height() - r.y() - r.height(), r.width(), r.height()};
    case 3:
        return {panel.height() - r.y() - r.height(), r.x(), r.height(), r.width()};
    }
    return r;
}

// The compositor counts from the mode the panel is driven with, which lies
// where the reader's coordinates stand upright.  wl_output's transforms (0 to
// 3; 4 to 7 are mirrored) turn the other way: the opposite sign put the target
// on the far side in both upright positions.  -1: the mode is not this
// panel's, or the logical size is still that of the rotation before.
inline int panelTransform(const QSize &panel, const QSize &mode, int transform, const QSizeF &logical)
{
    if (transform > 3 || (mode != panel && mode != panel.transposed()))
        return -1;
    const int whole = ((mode == panel ? 0 : 1) - transform) & 3;
    const bool upright = (panel.width() < panel.height()) != bool(whole & 1);
    return upright == (logical.width() < logical.height()) ? whole : -1;
}

inline QRectF logicalRect(const QRectF &sensor, const QSize &panel, int transform, const QSizeF &logical)
{
    const QRectF r = rotateRect(sensor, panel, transform);
    const QSizeF out = transform & 1 ? panel.transposed() : panel;
    const qreal sx = logical.width() / out.width(), sy = logical.height() / out.height();
    return {r.x() * sx, r.y() * sy, r.width() * sx, r.height() * sy};
}
