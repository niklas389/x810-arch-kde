/*
    SPDX-FileCopyrightText: 2026 x810-arch-kde
    SPDX-License-Identifier: GPL-2.0-or-later

    A KWin effect: while a pen hovers over the screen, a small circle marks
    its position instead of the cursor, as One UI shows the S Pen.  A mouse
    keeps its cursor: the circle follows tablet tools only, and the cursor is
    hidden only from the pen's coming near until it has left.

    The defaults are the measures of One UI's ring on this tablet, taken
    from its picture: a line 0.97 wide around a radius of 2.22 (to the
    line's middle), the outer half of it grey and the inner half nearly
    white, so that it shows on light and on dark.  They can be set in
    kwinrc, in logical pixels:

        [Effect-gts9p_pen_circle]
        Radius=2.22
        LineWidth=0.97
        Color=#9d9d9d
        InnerWidth=0.5
        InnerColor=#b9eff4
        Opacity=1.0

    (InnerWidth=0 for a line of one colour)

    and are read again on
        qdbus6 org.kde.KWin /Effects reconfigureEffect gts9p_pen_circle

    The drawing follows KWin's own mouseclick effect.
*/

#include "core/inputdevice.h"
#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "effect/effect.h"
#include "effect/effecthandler.h"
#include "input_event.h"
#include "opengl/glshader.h"
#include "opengl/glshadermanager.h"
#include "opengl/glvertexbuffer.h"

#include <KConfigGroup>
#include <KSharedConfig>

#include <QColor>
#include <QList>
#include <QVector2D>
#include <QVector4D>

#include <algorithm>
#include <cmath>

namespace KWin
{

static const int SEGMENTS = 48;

class PenCursorEffect : public Effect
{
    Q_OBJECT

public:
    PenCursorEffect();
    ~PenCursorEffect() override;

    void reconfigure(ReconfigureFlags flags) override;
    bool paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen) override;
    bool isActive() const override;

    bool tabletToolProximity(TabletToolProximityEvent *event) override;
    bool tabletToolAxis(TabletToolAxisEvent *event) override;
    bool tabletToolTip(TabletToolTipEvent *event) override;

    static bool supported();

private:
    void setNear(bool near);
    void moveTo(const QPointF &position);
    void repaint() const;
    void ring(const RenderViewport &viewport, qreal inner, qreal outer, const QVector4D &color) const;

    bool m_near = false; // a pen is in range
    bool m_down = false; // its tip is on the screen
    bool m_test = false; // say once that the circle was drawn
    QPointF m_position;
    qreal m_radius = 2.22; // logical pixels, to the middle of the line
    qreal m_line = 0.97;
    qreal m_innerLine = 0.5; // the part of the line, from its inner edge, in the inner colour
    QVector4D m_color, m_innerColor; // with the alpha multiplied in
};

PenCursorEffect::PenCursorEffect()
{
    reconfigure(ReconfigureAll);
    // For trying the drawing without a pen: GTS9P_PEN_CURSOR_TEST=x,y, which
    // also has the first circle reported in KWin's log.
    const QList<QByteArray> test = qgetenv("GTS9P_PEN_CURSOR_TEST").split(',');
    if (test.size() == 2) {
        m_position = QPointF(test[0].toDouble(), test[1].toDouble());
        m_test = true;
        setNear(true);
    }
}

PenCursorEffect::~PenCursorEffect()
{
    setNear(false);
}

void PenCursorEffect::reconfigure(ReconfigureFlags)
{
    repaint();
    effects->config()->reparseConfiguration();
    const KConfigGroup group = effects->config()->group(QStringLiteral("Effect-gts9p_pen_circle"));
    m_radius = std::clamp(group.readEntry("Radius", 2.22), 1.0, 40.0);
    m_line = std::clamp(group.readEntry("LineWidth", 0.97), 0.3, 10.0);
    m_innerLine = std::clamp(group.readEntry("InnerWidth", 0.5), 0.0, m_line);
    const float alpha = std::clamp(group.readEntry("Opacity", 1.0), 0.05, 1.0);
    const auto colour = [&group, alpha](const char *key, const QColor &fallback) {
        QColor color(group.readEntry(key, fallback.name()));
        if (!color.isValid()) {
            color = fallback;
        }
        return QVector4D(color.redF() * alpha, color.greenF() * alpha, color.blueF() * alpha, alpha);
    };
    m_color = colour("Color", QColor(0x9d, 0x9d, 0x9d));
    m_innerColor = m_innerLine > 0 ? colour("InnerColor", QColor(0xb9, 0xef, 0xf4)) : m_color;
    repaint();
}

bool PenCursorEffect::supported()
{
    return effects->isOpenGLCompositing();
}

bool PenCursorEffect::isActive() const
{
    return m_near && !m_down;
}

void PenCursorEffect::setNear(bool near)
{
    if (m_near == near) {
        return;
    }
    m_near = near;
    // Every hideCursor() has its showCursor(): KWin counts them.
    if (near) {
        effects->hideCursor();
    } else {
        effects->showCursor();
        m_down = false;
    }
    repaint();
}

void PenCursorEffect::repaint() const
{
    const qreal reach = m_radius + m_line + 2;
    effects->addRepaint(RectF(m_position.x() - reach, m_position.y() - reach, 2 * reach, 2 * reach));
}

void PenCursorEffect::moveTo(const QPointF &position)
{
    if (position == m_position) {
        return;
    }
    repaint();
    m_position = position;
    repaint();
}

bool PenCursorEffect::tabletToolProximity(TabletToolProximityEvent *event)
{
    const bool near = event->type == TabletToolProximityEvent::EnterProximity;
    if (near) {
        m_position = event->position;
    }
    setNear(near);
    return false;
}

bool PenCursorEffect::tabletToolAxis(TabletToolAxisEvent *event)
{
    // A pen that was in range before the effect was loaded.
    setNear(true);
    moveTo(event->position);
    return false;
}

bool PenCursorEffect::tabletToolTip(TabletToolTipEvent *event)
{
    setNear(true);
    m_down = event->type == TabletToolTipEvent::Press;
    moveTo(event->position);
    repaint();
    return false;
}

void PenCursorEffect::ring(const RenderViewport &viewport, qreal inner, qreal outer, const QVector4D &color) const
{
    const float scale = viewport.scale();
    QList<QVector2D> vertices;
    vertices.reserve(2 * (SEGMENTS + 1));
    for (int i = 0; i <= SEGMENTS; ++i) {
        const float angle = 2 * M_PI * (i % SEGMENTS) / SEGMENTS;
        const float c = std::cos(angle), s = std::sin(angle);
        vertices.push_back(QVector2D((m_position.x() + outer * c) * scale, (m_position.y() + outer * s) * scale));
        vertices.push_back(QVector2D((m_position.x() + inner * c) * scale, (m_position.y() + inner * s) * scale));
    }
    GLVertexBuffer *vbo = GLVertexBuffer::streamingBuffer();
    vbo->reset();
    vbo->setVertices(vertices);
    ShaderManager::instance()->getBoundShader()->setUniform(GLShader::ColorUniform::Color, color);
    vbo->render(GL_TRIANGLE_STRIP);
}

bool PenCursorEffect::paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen)
{
    if (!effects->paintScreen(renderTarget, viewport, mask, deviceRegion, screen)) {
        return false;
    }
    if (!isActive()) {
        return true;
    }

    GLShader *shader = ShaderManager::instance()->pushShader(ShaderTrait::UniformColor | ShaderTrait::TransformColorspace);
    shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix, viewport.projectionMatrix());
    shader->setColorspaceUniforms(ColorDescription::sRGB, renderTarget.colorDescription(), RenderingIntent::Perceptual);
    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);

    // One device pixel at half strength across each edge of the line
    // stands in for anti-aliasing.
    const qreal half = 0.5 / viewport.scale();
    const qreal inner = m_radius - m_line / 2, outer = m_radius + m_line / 2;
    if (outer - inner <= 2 * half) {
        // Thinner than a device pixel: one pixel, as weak as the line is thin.
        ring(viewport, m_radius - half, m_radius + half, m_color * float((outer - inner) / (2 * half)));
    } else {
        const qreal split = std::clamp(inner + m_innerLine, inner + half, outer - half);
        ring(viewport, inner - half, inner + half, m_innerColor / 2);
        ring(viewport, inner + half, split, m_innerColor);
        ring(viewport, split, outer - half, m_color);
        ring(viewport, outer - half, outer + half, m_color / 2);
    }

    glDisable(GL_BLEND);
    ShaderManager::instance()->popShader();
    if (m_test) {
        m_test = false;
        qInfo("gts9p_pen_circle: circle drawn at %g,%g, scale %g, GL error 0x%x",
              m_position.x(), m_position.y(), viewport.scale(), unsigned(glGetError()));
    }
    return true;
}

KWIN_EFFECT_FACTORY_SUPPORTED(PenCursorEffect,
                              "metadata.json",
                              return PenCursorEffect::supported();)

} // namespace KWin

#include "pencircle.moc"
