/*
    SPDX-FileCopyrightText: 2026 x810-arch-kde
    SPDX-License-Identifier: GPL-2.0-or-later

    A KWin effect: while a pen hovers over the screen, a small circle marks
    its position instead of the cursor, as One UI shows the S Pen.  A mouse
    keeps its cursor: the circle follows tablet tools only, and the cursor is
    hidden only from the pen's coming near until it has left.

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

#include <QList>
#include <QVector2D>
#include <QVector4D>

#include <cmath>

namespace KWin
{

// In logical pixels.
static const qreal RADIUS = 6.0;
static const qreal LINE = 1.3;
static const qreal SHADE = 0.9; // a darker rim on both sides, for light backgrounds
static const int SEGMENTS = 48;

class PenCursorEffect : public Effect
{
    Q_OBJECT

public:
    PenCursorEffect();
    ~PenCursorEffect() override;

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
};

PenCursorEffect::PenCursorEffect()
{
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
    const qreal reach = RADIUS + LINE + SHADE + 2;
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

    // Colours with the alpha multiplied in.  One device pixel at half
    // strength on either side of the line stands in for anti-aliasing.
    const qreal pixel = 1.0 / viewport.scale();
    const qreal inner = RADIUS - LINE / 2, outer = RADIUS + LINE / 2;
    const QVector4D shade(0.0, 0.0, 0.0, 0.28), soft(0.47, 0.47, 0.47, 0.47), line(0.94, 0.94, 0.94, 0.94);
    ring(viewport, inner - SHADE, inner - pixel, shade);
    ring(viewport, outer + pixel, outer + SHADE, shade);
    ring(viewport, inner - pixel, inner, soft);
    ring(viewport, outer, outer + pixel, soft);
    ring(viewport, inner, outer, line);

    glDisable(GL_BLEND);
    ShaderManager::instance()->popShader();
    if (m_test) {
        m_test = false;
        qInfo("gts9p_pen_cursor: circle drawn at %g,%g, scale %g, GL error 0x%x",
              m_position.x(), m_position.y(), viewport.scale(), unsigned(glGetError()));
    }
    return true;
}

KWIN_EFFECT_FACTORY_SUPPORTED(PenCursorEffect,
                              "metadata.json",
                              return PenCursorEffect::supported();)

} // namespace KWin

#include "pencursor.moc"
