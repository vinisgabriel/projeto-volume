import sys
from PyQt6.QtCore import Qt, QTimer, QRectF, pyqtSignal, QObject
from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QPainterPath

from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL, COMObject
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume, IAudioEndpointVolumeCallback


class VolumeSignal(QObject):
    changed = pyqtSignal(int, bool)


class AudioCallback(COMObject):
    _com_interfaces_ = [IAudioEndpointVolumeCallback]

    def __init__(self, signal):
        super().__init__()
        self.signal = signal

    def OnNotify(self, pNotify):
        data = pNotify.contents
        new_vol = int(round(data.fMasterVolume * 100))
        is_muted = bool(data.bMuted)
        self.signal.changed.emit(new_vol, is_muted)
        return 0


class VolumeHUD(QWidget):
    def __init__(self):
        super().__init__()
        self.current_volume = 0
        self.is_muted = False

        # Timer fixo reutilizável para padronizar o tempo de exibição
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.hide)

        self.init_ui()
        self.init_audio_listener()

    def init_audio_listener(self):
        device = AudioUtilities.GetSpeakers()
        if hasattr(device, 'EndpointVolume'):
            self.volume_control = device.EndpointVolume
        elif hasattr(device, 'Activate'):
            interface = device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            self.volume_control = cast(interface, POINTER(IAudioEndpointVolume))
        else:
            interface = device.client.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            self.volume_control = cast(interface, POINTER(IAudioEndpointVolume))

        self.current_volume = int(round(self.volume_control.GetMasterVolumeLevelScalar() * 100))
        self.is_muted = self.volume_control.GetMute()

        self.signal = VolumeSignal()
        self.signal.changed.connect(self.on_volume_changed)
        self.callback = AudioCallback(self.signal)
        self.volume_control.RegisterControlChangeNotify(self.callback)

    def init_ui(self):
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(200, 200)
        self.center_on_screen()

    def center_on_screen(self):
        screen = QApplication.primaryScreen().geometry()
        x = (screen.width() - self.width()) // 2
        y = (screen.height() - self.height()) // 2
        self.move(x, y)

    def on_volume_changed(self, volume, is_muted):
        self.current_volume = volume
        self.is_muted = is_muted
        self.show_hud()

    def show_hud(self):
        self.center_on_screen()
        self.show()
        self.update()

        # Reinicia o timer para 2000 ms (2 segundos) a cada alteração de volume
        self.hide_timer.start(2000)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fundo Quadrado com Cantos Arredondados
        bg_rect = QRectF(10, 10, 180, 180)
        bg_color = QColor(140, 140, 140, 230)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(bg_color)
        painter.drawRoundedRect(bg_rect, 25, 25)

        # Ícone de Alto-falante e Blocos
        volume = self.current_volume
        is_muted = self.is_muted or volume == 0
        self.draw_speaker_icon(painter, is_muted, volume)
        self.draw_volume_blocks(painter, volume, is_muted)

    def draw_speaker_icon(self, painter, is_muted, volume):
        painter.save()
        pen = QPen(QColor(255, 255, 255), 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(QColor(255, 255, 255))

        path = QPainterPath()
        path.moveTo(70, 92)
        path.lineTo(82, 92)
        path.lineTo(96, 78)
        path.lineTo(96, 122)
        path.lineTo(82, 108)
        path.lineTo(70, 108)
        path.closeSubpath()
        painter.drawPath(path)

        if not is_muted:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if volume > 0:
                painter.drawArc(88, 88, 24, 24, -45 * 16, 90 * 16)
            if volume > 33:
                painter.drawArc(84, 82, 36, 36, -45 * 16, 90 * 16)
            if volume > 66:
                painter.drawArc(80, 76, 48, 48, -45 * 16, 90 * 16)

        painter.restore()

    def draw_volume_blocks(self, painter, volume, is_muted):
        total_blocks = 16
        active_blocks = 0 if is_muted else int(round((volume / 100.0) * total_blocks))

        start_x = 30
        y = 160
        block_width = 7
        block_height = 8
        spacing = 2.5

        for i in range(total_blocks):
            x = start_x + i * (block_width + spacing)
            rect = QRectF(x, y, block_width, block_height)

            if i < active_blocks:
                painter.setBrush(QColor(255, 255, 255))
            else:
                painter.setBrush(QColor(90, 90, 90, 180))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(rect)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    hud = VolumeHUD()
    sys.exit(app.exec())