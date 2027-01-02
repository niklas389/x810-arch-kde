// SPDX-License-Identifier: MIT
// The fingerprint reader's target under Plasma: a small window over the
// reader, on the overlay layer and above the lock screen.
//
// It speaks galaxy-companion-hardware's FingerprintTarget1 and nothing else:
// when the driver asks for light (LightRequested) it draws a white disc,
// waits until the compositor reports that frame as shown on the screen, and
// says so (Presented).  Only then does the driver raise the panel's
// brightness.  The kernel darkens the rest of the picture in the same frame
// (fod_kernel_dim, fod_dim_round); without such a kernel there is no target.
//
// The window is painted by the processor into shared memory, so no graphics
// driver takes part in it.
#include "geometry.h"
#include "lottie.h"

#include "kde-lockscreen-overlay-v1-client-protocol.h"
#include "presentation-time-client-protocol.h"

#include <LayerShellQt/Window>
#include <QDBusConnection>
#include <QDBusInterface>
#include <QDBusMessage>
#include <QDBusObjectPath>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDBusReply>
#include <QDBusServiceWatcher>
#include <QDBusVariant>
#include <QDBusArgument>
#include <QElapsedTimer>
#include <QFile>
#include <QGuiApplication>
#include <QPainter>
#include <QRasterWindow>
#include <QScreen>
#include <QTimer>
#include <qpa/qplatformnativeinterface.h>
#include <memory>
#include <unistd.h>

using namespace Qt::StringLiterals;

namespace
{
const auto Bus = u"io.github.agcarbajo.GalaxyCompanion.Hardware"_s;
const auto Path = u"/io/github/agcarbajo/GalaxyCompanion/Hardware"_s;
const auto Target = u"io.github.agcarbajo.GalaxyCompanion.FingerprintTarget1"_s;
const auto Properties = u"org.freedesktop.DBus.Properties"_s;
const auto Login = u"org.freedesktop.login1"_s;
constexpr QSize Panel(1752, 2800); // the Tab S9+ held upright, as SensorRect counts
constexpr int PresentLimitMs = 1000; // the driver's own limit
constexpr int BoostLimitMs = 1500; // the longest white disc without a boost
constexpr double AnimationSize = 1.78; // the file's width in radii of the reader
constexpr double Armed = 0.85, Waiting = 0.3; // opacity

void say(const QString &text)
{
    fprintf(stderr, "%s\n", qPrintable(text));
}

QByteArray readFile(const QString &path)
{
    QFile file(path);
    return file.open(QIODevice::ReadOnly) ? file.readAll().trimmed() : QByteArray();
}

struct Output {
    wl_output *proxy = nullptr;
    uint32_t global = 0;
    QString name;
    QSize mode;
    int transform = 0;
};
}

class TargetWindow : public QRasterWindow
{
    Q_OBJECT
public:
    bool start(const QString &animations);

private Q_SLOTS:
    void lightRequested(qulonglong token);
    void lightReleased();
    void propertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &gone);
    void sessionChanged(const QString &interface, const QVariantMap &changed, const QStringList &gone);
    void verifyStatus(const QString &result, bool done);

protected:
    void paintEvent(QPaintEvent *) override;
    void closeEvent(QCloseEvent *) override
    {
        // The screen went away; the service manager starts this again.
        say(u"the compositor closed the window"_s);
        QCoreApplication::exit(1);
    }

private:
    struct LitFrame {
        TargetWindow *window;
        qulonglong token; // the request it was painted for
    };
    struct Step {
        const Lottie *animation;
        double hold;
    };

    bool bindWayland();
    void place();
    void watchSession();
    void claim();
    void readProperties();
    void apply(const QVariantMap &values);
    QTimer m_retry; // of a claim that was refused
    void sync();
    void release();
    void play(const QList<Step> &steps);
    QDBusPendingCall call(const QString &method, const QVariantList &args = {});
    void drawAnimation(QPainter &p, const Lottie &animation, double seconds, const QPointF &centre, double radius, double alpha);
    void feedback(qulonglong token, bool shown);

    static const wl_registry_listener RegistryListener;
    static const wl_output_listener OutputListener;
    static const wp_presentation_feedback_listener FeedbackListener;

    wl_display *m_display = nullptr;
    wl_registry *m_registry = nullptr;
    wp_presentation *m_presentation = nullptr;
    kde_lockscreen_overlay_v1 *m_lockOverlay = nullptr;
    QList<Output *> m_outputs;
    LayerShellQt::Window *m_layer = nullptr;

    QRectF m_sensor; // upright panel pixels
    QRectF m_rect; // in this window
    std::optional<Lottie> m_toUnlock, m_toSuccess, m_toError, m_fromError;
    QList<Step> m_playing;
    QElapsedTimer m_playingSince;

    QString m_owner;
    bool m_claimed = false, m_claiming = false;
    bool m_active = false, m_locked = false, m_illuminated = false, m_visible = false;
    bool m_light = false; // the disc is asked for
    bool m_read = false; // the light was asked for since the last result
    qulonglong m_token = 0; // not yet reported as shown
    QElapsedTimer m_requested;
    QTimer m_lightLimit;
};

// -- Wayland ----------------------------------------------------------------

const wl_output_listener TargetWindow::OutputListener = {
    .geometry = [](void *data, wl_output *, int32_t, int32_t, int32_t, int32_t, int32_t, const char *, const char *,
                   int32_t transform) { static_cast<Output *>(data)->transform = transform; },
    .mode = [](void *data, wl_output *, uint32_t flags, int32_t width, int32_t height, int32_t) {
        if (flags & WL_OUTPUT_MODE_CURRENT)
            static_cast<Output *>(data)->mode = {width, height};
    },
    .done = [](void *, wl_output *) {
        // Qt hears of it in the same batch of events: place the window after that.
        QMetaObject::invokeMethod(qApp, [] {
            for (QWindow *window : QGuiApplication::allWindows()) {
                if (auto *target = qobject_cast<TargetWindow *>(window))
                    target->place();
            }
        }, Qt::QueuedConnection);
    },
    .scale = [](void *, wl_output *, int32_t) {},
    .name = [](void *data, wl_output *, const char *name) { static_cast<Output *>(data)->name = QString::fromUtf8(name); },
    .description = [](void *, wl_output *, const char *) {},
};

const wl_registry_listener TargetWindow::RegistryListener = {
    .global = [](void *data, wl_registry *registry, uint32_t id, const char *name, uint32_t version) {
        auto *self = static_cast<TargetWindow *>(data);
        if (!qstrcmp(name, wp_presentation_interface.name)) {
            self->m_presentation = static_cast<wp_presentation *>(wl_registry_bind(registry, id, &wp_presentation_interface, 1));
        } else if (!qstrcmp(name, kde_lockscreen_overlay_v1_interface.name)) {
            self->m_lockOverlay = static_cast<kde_lockscreen_overlay_v1 *>(
                wl_registry_bind(registry, id, &kde_lockscreen_overlay_v1_interface, 1));
        } else if (!qstrcmp(name, wl_output_interface.name) && version >= 4) {
            auto *output = new Output;
            output->global = id;
            output->proxy = static_cast<wl_output *>(wl_registry_bind(registry, id, &wl_output_interface, 4));
            self->m_outputs.append(output);
            wl_output_add_listener(output->proxy, &OutputListener, output);
        }
    },
    .global_remove = [](void *data, wl_registry *, uint32_t id) {
        auto *self = static_cast<TargetWindow *>(data);
        for (Output *output : std::as_const(self->m_outputs)) {
            if (output->global == id) {
                self->m_outputs.removeOne(output);
                wl_output_release(output->proxy);
                delete output;
                break;
            }
        }
    },
};

const wp_presentation_feedback_listener TargetWindow::FeedbackListener = {
    .sync_output = [](void *, struct wp_presentation_feedback *, wl_output *) {},
    .presented = [](void *data, struct wp_presentation_feedback *feedback, uint32_t, uint32_t, uint32_t, uint32_t,
                    uint32_t, uint32_t, uint32_t) {
        wp_presentation_feedback_destroy(feedback);
        const std::unique_ptr<LitFrame> frame(static_cast<LitFrame *>(data));
        frame->window->feedback(frame->token, true);
    },
    .discarded = [](void *data, struct wp_presentation_feedback *feedback) {
        wp_presentation_feedback_destroy(feedback);
        const std::unique_ptr<LitFrame> frame(static_cast<LitFrame *>(data));
        frame->window->feedback(frame->token, false);
    },
};

bool TargetWindow::bindWayland()
{
    auto *native = qApp->nativeInterface<QNativeInterface::QWaylandApplication>();
    if (!native || !(m_display = native->display())) {
        say(u"not a Wayland session"_s);
        return false;
    }
    m_registry = wl_display_get_registry(m_display);
    wl_registry_add_listener(m_registry, &RegistryListener, this);
    wl_display_roundtrip(m_display); // the globals
    wl_display_roundtrip(m_display); // what the outputs say
    if (!m_presentation) {
        say(u"this compositor does not report when a frame is shown"_s);
        return false;
    }
    return true;
}

void TargetWindow::place()
{
    if (m_sensor.isEmpty() || !screen())
        return;
    for (const Output *output : std::as_const(m_outputs)) {
        if (output->name != screen()->name())
            continue;
        const QSizeF logical = screen()->size();
        const int transform = panelTransform(Panel, output->mode, output->transform, logical);
        if (transform < 0)
            return; // Qt or the output is still at the rotation before: called again
        const QRectF rect = logicalRect(m_sensor, Panel, transform, logical);
        // A square, so that a rotation moves the window and never resizes it;
        // two more units around the disc for its smooth edge.
        const int side = int(std::ceil(std::max(rect.width(), rect.height()))) + 5;
        const QPoint corner(int(std::floor(rect.x())) - 2, int(std::floor(rect.y())) - 2);
        m_rect = rect.translated(-corner);
        m_layer->setMargins({corner.x(), corner.y(), 0, 0});
        if (size() != QSize(side, side)) {
            m_layer->setDesiredSize({side, side});
            resize(side, side);
        }
        update(); // the margins hold from the next frame on
        return;
    }
}

// -- drawing ----------------------------------------------------------------

void TargetWindow::drawAnimation(QPainter &p, const Lottie &animation, double seconds, const QPointF &centre,
                                 double radius, double alpha)
{
    // Drawn whole first, then made transparent: its parts overlap.
    QImage image(size() * devicePixelRatio(), QImage::Format_ARGB32_Premultiplied);
    image.setDevicePixelRatio(devicePixelRatio());
    image.fill(Qt::transparent);
    QPainter to(&image);
    to.setRenderHint(QPainter::Antialiasing);
    const double scale = AnimationSize * radius / animation.width;
    to.translate(centre);
    to.scale(scale, scale);
    to.translate(-animation.width / 2, -animation.height / 2);
    animation.draw(to, seconds);
    to.end();
    p.setOpacity(alpha);
    p.drawImage(QPointF(0, 0), image);
    p.setOpacity(1);
}

void TargetWindow::paintEvent(QPaintEvent *)
{
    QPainter p(this);
    p.setCompositionMode(QPainter::CompositionMode_Source);
    p.fillRect(QRect(QPoint(0, 0), size()), Qt::transparent);
    p.setCompositionMode(QPainter::CompositionMode_SourceOver);
    p.setRenderHint(QPainter::Antialiasing);
    const QPointF centre = m_rect.center();
    const double radius = std::max(m_rect.width(), m_rect.height()) / 2;

    if (m_light) {
        p.setPen(Qt::NoPen);
        p.setBrush(Qt::white);
        p.drawEllipse(centre, radius, radius);
        if (m_token) {
            // Tells about the next commit of this surface, which is this frame's.
            auto *surface = static_cast<wl_surface *>(
                QGuiApplication::platformNativeInterface()->nativeResourceForWindow("surface", this));
            if (surface) {
                wp_presentation_feedback_add_listener(wp_presentation_feedback(m_presentation, surface),
                                                      &FeedbackListener, new LitFrame{this, m_token});
            }
        }
        return;
    }
    while (!m_playing.isEmpty()) {
        if (!m_playingSince.isValid())
            m_playingSince.start();
        const Step &step = m_playing.first();
        const double seconds = m_playingSince.nsecsElapsed() / 1e9;
        if (seconds < step.animation->seconds + step.hold) {
            drawAnimation(p, *step.animation, seconds, centre, radius, Armed);
            // The next frame, asked for after this one is done.
            QMetaObject::invokeMethod(this, [this] { update(); }, Qt::QueuedConnection);
            return;
        }
        m_playing.removeFirst();
        m_playingSince.invalidate();
    }
    if (!m_active && !m_locked)
        return; // nothing to show: an empty, transparent window
    const double alpha = m_active ? Armed : Waiting;
    if (m_toUnlock) {
        drawAnimation(p, *m_toUnlock, 0, centre, radius, alpha);
        return;
    }
    p.setOpacity(alpha);
    p.setPen(QPen(Qt::white, 4));
    p.setBrush(QColor(255, 255, 255, 64));
    p.drawEllipse(centre, radius - 2, radius - 2);
}

void TargetWindow::play(const QList<Step> &steps)
{
    if (!m_active && !m_locked && m_playing.isEmpty())
        return;
    m_playing = steps;
    m_playingSince.invalidate();
    update();
}

// -- the handshake ------------------------------------------------------------

void TargetWindow::lightRequested(qulonglong token)
{
    if (!m_claimed || !isExposed() || m_rect.isEmpty())
        return; // the driver gives up by itself; never report a frame that was not shown
    m_playing.clear();
    m_light = true;
    m_read = true;
    m_token = token;
    m_requested.start();
    m_lightLimit.start(PresentLimitMs);
    update();
}

void TargetWindow::feedback(qulonglong token, bool shown)
{
    if (!m_token || token != m_token)
        return; // of a request that is over
    if (!shown || m_requested.elapsed() >= PresentLimitMs) {
        update(); // once more, or off: the limit's timer decides
        return;
    }
    call(u"Presented"_s, {QVariant::fromValue(m_token)});
    m_token = 0;
    m_lightLimit.start(BoostLimitMs);
}

void TargetWindow::lightReleased()
{
    release();
}

void TargetWindow::release()
{
    m_lightLimit.stop();
    m_token = 0;
    if (m_light) {
        m_light = false;
        update();
    }
}

// -- D-Bus --------------------------------------------------------------------

QDBusPendingCall TargetWindow::call(const QString &method, const QVariantList &args)
{
    QDBusMessage message = QDBusMessage::createMethodCall(Bus, Path, Target, method);
    message.setArguments(args);
    message.setAutoStartService(false);
    const QDBusPendingCall pending = QDBusConnection::sessionBus().asyncCall(message, 2000);
    auto *watcher = new QDBusPendingCallWatcher(pending, this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [method](QDBusPendingCallWatcher *w) {
        if (w->isError())
            say(method + u": "_s + w->error().message());
        w->deleteLater();
    });
    return pending;
}

void TargetWindow::claim()
{
    if (m_claimed || m_claiming)
        return;
    m_claiming = true;
    auto *watcher = new QDBusPendingCallWatcher(call(u"ClaimTarget"_s, {u"plasma"_s}), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this](QDBusPendingCallWatcher *w) {
        w->deleteLater();
        m_claiming = false;
        m_claimed = !w->isError();
        // Refused: somebody else draws it.  Tried again when they let go, and
        // now and then in case that was missed.
        if (m_claimed)
            say(u"drawing the fingerprint target"_s);
        else
            m_retry.start(30000);
        readProperties();
    });
}

void TargetWindow::readProperties()
{
    QDBusMessage message = QDBusMessage::createMethodCall(Bus, Path, Properties, u"GetAll"_s);
    message.setArguments({Target});
    message.setAutoStartService(false);
    auto *watcher = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(message, 2000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this](QDBusPendingCallWatcher *w) {
        w->deleteLater();
        const QDBusPendingReply<QVariantMap> reply = *w;
        if (reply.isValid())
            apply(reply.value());
    });
}

void TargetWindow::propertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &)
{
    if (interface == Target)
        apply(changed);
}

void TargetWindow::apply(const QVariantMap &values)
{
    if (const auto it = values.find(u"SensorRect"_s); it != values.end()) {
        int x = 0, y = 0, w = 0, h = 0;
        const auto argument = it->value<QDBusArgument>();
        argument.beginStructure();
        argument >> x >> y >> w >> h;
        argument.endStructure();
        if (QRectF rect(x, y, w, h); rect != m_sensor) {
            m_sensor = rect;
            place();
        }
    }
    if (const auto it = values.find(u"Illuminated"_s); it != values.end()) {
        const bool lit = it->toBool();
        if (m_illuminated && !lit && !m_token)
            release(); // the boost is over
        m_illuminated = lit;
    }
    if (const auto it = values.find(u"Active"_s); it != values.end())
        m_active = it->toBool();
    if (const auto it = values.find(u"Owner"_s); it != values.end()) {
        const QString before = std::exchange(m_owner, it->toString());
        if (m_owner.isEmpty() && !before.isEmpty()) {
            m_claimed = m_visible = false;
            claim();
        }
    }
    sync();
}

void TargetWindow::sync()
{
    const bool visible = m_claimed && m_active;
    if (visible != m_visible) {
        m_visible = visible;
        if (m_claimed)
            call(u"SetTargetVisible"_s, {visible});
        if (!visible)
            release();
    }
    // Shown as soon as it is needed, never unmapped again: KWin animates a
    // window that appears or closes, an empty one shows nothing.
    if (m_claimed && !m_rect.isEmpty() && !isVisible()) {
        show();
        // Now the surface has its role, so KWin knows it as a window, and no
        // picture yet: the moment to ask for a place above the lock screen.
        auto *surface = static_cast<wl_surface *>(
            QGuiApplication::platformNativeInterface()->nativeResourceForWindow("surface", this));
        if (m_lockOverlay && surface)
            kde_lockscreen_overlay_v1_allow(m_lockOverlay, surface);
        else
            say(u"this compositor does not show windows above its lock screen"_s);
    }
    update();
}

void TargetWindow::verifyStatus(const QString &result, bool)
{
    // A scan that is called off ends as "no match" too: when the lock screen
    // starts a new one after its time is up, or the tablet goes to sleep.  Only
    // a read shows a result, and every read asks for the light first.
    const bool read = std::exchange(m_read, false);
    if (result == "verify-match"_L1) {
        const auto &animation = m_locked ? m_toUnlock : m_toSuccess;
        if (animation)
            play({{&*animation, 0.25}});
    } else if (!read) {
        return;
    } else if (result == "verify-no-match"_L1 || result.startsWith("verify-retry"_L1) || result.startsWith("verify-finger"_L1)) {
        if (m_toError && m_fromError)
            play({{&*m_toError, 0.6}, {&*m_fromError, 0}});
    }
}

void TargetWindow::sessionChanged(const QString &interface, const QVariantMap &changed, const QStringList &)
{
    if (interface != "org.freedesktop.login1.Session"_L1 || !changed.contains(u"LockedHint"_s))
        return;
    m_locked = changed[u"LockedHint"_s].toBool();
    sync();
}

// Whether the session is locked: the target shows there at once, faint until
// the reader is armed.
void TargetWindow::watchSession()
{
    QDBusConnection bus = QDBusConnection::systemBus();
    QDBusInterface manager(Login, u"/org/freedesktop/login1"_s, u"org.freedesktop.login1.Manager"_s, bus);
    const QDBusReply<QDBusObjectPath> user = manager.call(u"GetUser"_s, uint(getuid()));
    if (!user.isValid()) {
        say(u"lock state: "_s + user.error().message());
        return;
    }
    QDBusInterface properties(Login, user.value().path(), Properties, bus);
    const QDBusReply<QDBusVariant> display = properties.call(u"Get"_s, u"org.freedesktop.login1.User"_s, u"Display"_s);
    if (!display.isValid())
        return;
    QString id;
    QDBusObjectPath session;
    const auto argument = display.value().variant().value<QDBusArgument>();
    argument.beginStructure();
    argument >> id >> session;
    argument.endStructure();
    bus.connect(Login, session.path(), Properties, u"PropertiesChanged"_s, this,
                SLOT(sessionChanged(QString, QVariantMap, QStringList)));
    QDBusInterface state(Login, session.path(), Properties, bus);
    const QDBusReply<QDBusVariant> locked = state.call(u"Get"_s, u"org.freedesktop.login1.Session"_s, u"LockedHint"_s);
    m_locked = locked.isValid() && locked.value().variant().toBool();
}

bool TargetWindow::start(const QString &animations)
{
    if (!bindWayland())
        return false;
    QScreen *internal = QGuiApplication::primaryScreen();
    for (QScreen *screen : QGuiApplication::screens()) {
        if (screen->name().startsWith("DSI-"_L1) || screen->name().startsWith("eDP-"_L1)) {
            internal = screen;
            break;
        }
    }
    if (!internal)
        return false;
    setScreen(internal);
    connect(internal, &QScreen::geometryChanged, this, &TargetWindow::place);

    QSurfaceFormat transparent = format();
    transparent.setAlphaBufferSize(8);
    setFormat(transparent);
    // Touches pass through: the reader gets the finger, the desktop the rest.
    setFlags(Qt::FramelessWindowHint | Qt::WindowTransparentForInput | Qt::WindowDoesNotAcceptFocus);
    m_layer = LayerShellQt::Window::get(this);
    m_layer->setScope(u"galaxy-companion-fingerprint"_s);
    m_layer->setLayer(LayerShellQt::Window::LayerOverlay);
    m_layer->setKeyboardInteractivity(LayerShellQt::Window::KeyboardInteractivityNone);
    m_layer->setActivateOnShow(false);
    m_layer->setExclusiveZone(-1);
    m_layer->setAnchors(LayerShellQt::Window::Anchors(LayerShellQt::Window::AnchorTop | LayerShellQt::Window::AnchorLeft));
    m_layer->setScreen(internal);

    m_toUnlock = Lottie::load(animations + "/to-unlock.json"_L1);
    m_toSuccess = Lottie::load(animations + "/to-success.json"_L1);
    m_toError = Lottie::load(animations + "/to-error.json"_L1);
    m_fromError = Lottie::load(animations + "/from-error.json"_L1);
    if (!m_toUnlock)
        say(u"no animations in "_s + animations + u": a plain ring instead"_s);

    m_retry.setSingleShot(true);
    connect(&m_retry, &QTimer::timeout, this, &TargetWindow::claim);
    m_lightLimit.setSingleShot(true);
    connect(&m_lightLimit, &QTimer::timeout, this, [this] {
        if (m_token)
            say(u"the lit frame was not shown within a second"_s);
        else if (m_illuminated)
            return; // LightReleased, or the end of the boost, puts it out
        release();
    });

    watchSession();
    QDBusConnection::systemBus().connect(u"net.reactivated.Fprint"_s, {}, u"net.reactivated.Fprint.Device"_s,
                                         u"VerifyStatus"_s, this, SLOT(verifyStatus(QString, bool)));
    QDBusConnection bus = QDBusConnection::sessionBus();
    bus.connect(Bus, Path, Target, u"LightRequested"_s, this, SLOT(lightRequested(qulonglong)));
    bus.connect(Bus, Path, Target, u"LightReleased"_s, this, SLOT(lightReleased()));
    bus.connect(Bus, Path, Properties, u"PropertiesChanged"_s, this, SLOT(propertiesChanged(QString, QVariantMap, QStringList)));
    auto *service = new QDBusServiceWatcher(Bus, bus, QDBusServiceWatcher::WatchForOwnerChange, this);
    connect(service, &QDBusServiceWatcher::serviceOwnerChanged, this,
            [this](const QString &, const QString &, const QString &now) {
                m_claimed = m_active = m_illuminated = m_visible = false;
                release();
                update();
                if (!now.isEmpty())
                    claim();
            });
    claim();
    return true;
}

int main(int argc, char **argv)
{
    // For tests: other places for the panel's attributes and the animations.
    const QString backlight = qEnvironmentVariable("GTS9P_TARGET_BACKLIGHT", u"/sys/class/backlight/ae94000.dsi.0"_s);
    QString animations = qEnvironmentVariable("GTS9P_TARGET_ANIMATIONS", u"/etc/gts9p-fingerprint-animations"_s);
    if (!QFile::exists(animations))
        animations = u"/usr/share/gts9p-fingerprint/animations"_s;
    if (readFile(backlight + "/fod_kernel_dim"_L1) != "1" || readFile(backlight + "/fod_dim_round"_L1) != "1") {
        say(u"this kernel does not darken the picture itself: no fingerprint target"_s);
        return 0;
    }
    qputenv("QT_QPA_PLATFORM", "wayland");
    QGuiApplication app(argc, argv);
    app.setApplicationName(u"gts9p-fingerprint-target"_s);
    app.setQuitOnLastWindowClosed(false);
    TargetWindow window;
    return window.start(animations) ? app.exec() : 1;
}

#include "main.moc"
