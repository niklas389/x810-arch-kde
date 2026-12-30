// SPDX-License-Identifier: MIT
// A small renderer for the vector animations (Lottie files) Android draws its
// fingerprint symbols with; the same subset as gts9p_lottie.py: shape layers
// with groups, paths, rounded rectangles, fills, strokes, trims, transforms.
#pragma once
#include <QJsonArray>
#include <QJsonObject>
#include <QPainter>
#include <optional>

class Lottie
{
public:
    // Nothing when the file is missing or needs more than this can draw.
    static std::optional<Lottie> load(const QString &path);
    // Draws the picture at a time into 0..width x 0..height, white where
    // Android takes its accent colour, without Android's backdrop.
    void draw(QPainter &p, double seconds) const;
    double width = 0, height = 0, seconds = 0;

private:
    double m_first = 0, m_last = 0, m_rate = 1;
    QJsonArray m_layers;
};
