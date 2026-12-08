# -*- coding: utf-8 -*-
"""Winamp Classic 桌面版 MP3 播放器（PyQt6）。

特色：
- 高度還原經典 Winamp Classic 三層堆疊介面（主播放器、10 段等化器、播放清單）。
- 採用 PyQt6.QtMultimedia 原生音訊引擎，免安裝 ffmpeg 即可播放 MP3 / WAV / FLAC / M4A / OGG。
- 支援從檔案總管直接拖曳音訊檔或整個資料夾進入視窗播放，並以 mutagen 解析真實位元率與取樣率。
- 支援無邊框拖曳、面板收合（EQ / PL）、即時動態頻譜／示波器、等化器曲線與經典快捷鍵。
"""

import math
import os
import random
import struct
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

# 隱藏 Qt6 內建 FFmpeg 後端在啟動時輸出至終端機的編碼器偵測雜訊
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")
os.environ.setdefault("AV_LOG_LEVEL", "quiet")

from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

try:
    from mutagen import File as MutagenFile
except Exception:  # pragma: no cover
    MutagenFile = None


AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".wma", ".opus"}

EQ_BANDS = [
    (70, "70"),
    (180, "180"),
    (320, "320"),
    (600, "600"),
    (1000, "1K"),
    (3000, "3K"),
    (6000, "6K"),
    (12000, "12K"),
    (14000, "14K"),
    (16000, "16K"),
]

EQ_PRESETS = {
    "Flat（平坦 0dB）": (0.0, [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    "Rock（搖滾）": (0.0, [4.5, 3.0, -2.5, -4.0, -1.5, 2.5, 5.0, 6.5, 6.5, 6.5]),
    "Pop（流行）": (0.0, [-1.5, 2.5, 4.0, 4.5, 3.0, -0.5, -1.5, -1.5, -1.0, -1.0]),
    "Classic（古典）": (0.0, [0, 0, 0, 0, 0, 0, -4.0, -4.0, -4.0, -5.5]),
    "Full Bass（重低音）": (-1.0, [6.0, 6.0, 5.5, 3.5, 1.0, -2.0, -4.5, -5.5, -6.0, -6.0]),
    "Full Treble（高音強化）": (-1.0, [-5.5, -5.5, -5.5, -2.0, 1.5, 6.0, 8.5, 9.0, 9.0, 9.5]),
    "Techno / Electronic": (0.0, [4.5, 3.5, 0.0, -3.0, -2.5, 0.0, 4.5, 5.5, 5.5, 5.0]),
    "Vocal（人聲清晰）": (0.0, [-2.0, -3.0, -2.0, 1.5, 4.5, 5.0, 3.5, 1.0, -1.0, -2.0]),
}


@dataclass
class TrackItem:
    path: str
    title: str
    duration: float = 0.0
    bitrate: int = 128
    sample_rate: int = 44
    channels: int = 2
    is_demo: bool = False


def format_duration(seconds: float) -> str:
    if seconds <= 0:
        return "0:00"
    total = int(seconds)
    return f"{total // 60}:{total % 60:02d}"


def format_lcd_time(seconds: float, negative: bool = False) -> str:
    total = max(0, int(seconds))
    prefix = "-" if negative else ""
    return f"{prefix}{total // 60:02d}:{total % 60:02d}"


def read_audio_metadata(file_path: str) -> TrackItem:
    p = Path(file_path)
    title = p.stem
    duration = 0.0
    bitrate = 128
    sample_rate = 44
    channels = 2

    if MutagenFile is not None:
        try:
            audio = MutagenFile(file_path, easy=True)
            if audio is not None:
                if getattr(audio, "info", None):
                    info = audio.info
                    duration = float(getattr(info, "length", 0.0) or 0.0)
                    raw_br = getattr(info, "bitrate", 0) or 0
                    if raw_br > 0:
                        bitrate = max(32, int(round(raw_br / 1000)))
                    raw_sr = getattr(info, "sample_rate", 0) or 0
                    if raw_sr > 0:
                        sample_rate = int(round(raw_sr / 1000))
                    channels = int(getattr(info, "channels", 2) or 2)

                tags = getattr(audio, "tags", None)
                if tags:
                    artist = tags.get("artist", [None])[0]
                    song = tags.get("title", [None])[0]
                    if artist and song:
                        title = f"{artist} - {song}"
                    elif song:
                        title = str(song)
        except Exception:
            pass

    return TrackItem(
        path=file_path,
        title=title,
        duration=duration,
        bitrate=bitrate,
        sample_rate=sample_rate,
        channels=channels,
        is_demo=False,
    )


def ensure_demo_wav_file() -> str:
    """在系統暫存目錄產生一段約 16 秒的復古合成音軌，讓首次開啟也能直接點播放試聽。"""
    demo_path = Path(tempfile.gettempdir()) / "winamp_classic_demo_synth.wav"
    if demo_path.exists() and demo_path.stat().st_size > 100_000:
        return str(demo_path)

    sample_rate = 22050
    duration_sec = 16
    total_samples = sample_rate * duration_sec
    bass_notes = [110.0, 110.0, 87.31, 98.0]
    arp_notes = [
        220, 261.63, 329.63, 440, 329.63, 261.63, 220, 329.63,
        220, 261.63, 329.63, 523.25, 440, 329.63, 261.63, 329.63,
        174.61, 220, 261.63, 349.23, 261.63, 220, 174.61, 261.63,
        196.0, 246.94, 293.66, 392.0, 293.66, 246.94, 196.0, 293.66,
    ]
    beat_sec = 0.5
    step_sec = 0.25

    frames = bytearray()
    for i in range(total_samples):
        t = i / sample_rate
        bar_idx = int(t / (beat_sec * 4)) % len(bass_notes)
        step_idx = int(t / step_sec) % len(arp_notes)
        step_local = t % step_sec
        beat_local = t % beat_sec

        kick_env = math.exp(-beat_local * 22.0)
        kick_freq = 52.0 + 120.0 * math.exp(-beat_local * 38.0)
        kick = math.sin(2.0 * math.pi * kick_freq * beat_local) * kick_env * 0.40

        bf = bass_notes[bar_idx]
        bass_phase = (t * bf) % 1.0
        bass = ((bass_phase * 2.0 - 1.0) * 0.5 + math.sin(2.0 * math.pi * bf * t) * 0.5) * (
            0.26 * math.exp(-step_local * 4.5) + 0.08
        )

        af = arp_notes[step_idx]
        arp_env = math.exp(-step_local * 7.5)
        arp = (
            math.sin(2.0 * math.pi * af * t) * 0.65
            + math.sin(2.0 * math.pi * af * 2.0 * t) * 0.25
        ) * arp_env * 0.28

        fade = 1.0
        if t < 0.08:
            fade = t / 0.08
        elif t > duration_sec - 0.15:
            fade = max(0.0, (duration_sec - t) / 0.15)

        val = max(-0.95, min(0.95, (kick + bass + arp) * fade))
        sample = int(val * 32767)
        frames += struct.pack("<hh", sample, sample)

    with wave.open(str(demo_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))

    return str(demo_path)


# ==================== 自繪復古元件 ====================


class TitleBarWidget(QWidget):
    """經典 Winamp 金線標題列，支援按住拖曳整個視窗。"""

    def __init__(
        self,
        title: str,
        show_bolt: bool = False,
        buttons: Optional[List[tuple]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.title_text = title
        self.show_bolt = show_bolt
        self.setFixedHeight(20)
        self._drag_offset: Optional[QPoint] = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 5, 0)
        layout.setSpacing(3)
        layout.addStretch(1)

        if buttons:
            for btn_def in buttons:
                if len(btn_def) == 4:
                    label, tooltip, callback, btn_width = btn_def
                else:
                    label, tooltip, callback = btn_def
                    btn_width = 13
                btn = QPushButton(label, self)
                btn.setObjectName("miniWinBtn")
                btn.setFixedSize(btn_width, 13)
                btn.setToolTip(tooltip)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(callback)
                layout.addWidget(btn)

    def set_title(self, title: str):
        self.title_text = title
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor("#464869"))
        grad.setColorAt(0.55, QColor("#2a2c44"))
        grad.setColorAt(1.0, QColor("#1c1d2f"))
        p.fillRect(0, 0, w, h, grad)

        p.setPen(QColor("#0d0d17"))
        p.drawLine(0, h - 1, w, h - 1)

        font = QFont("Tahoma", 8, QFont.Weight.Bold)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.9)
        p.setFont(font)
        fm = p.fontMetrics()
        text_w = fm.horizontalAdvance(self.title_text)
        center_x = w // 2
        text_left = center_x - text_w // 2
        text_right = center_x + text_w // 2

        left_start = 20 if self.show_bolt else 7
        right_end = w - (66 if self.show_bolt else 24)

        # 左側閃電小圖示
        if self.show_bolt:
            bolt = QPolygonF(
                [
                    QPointF(11, 3),
                    QPointF(6.5, 10.5),
                    QPointF(10, 10.5),
                    QPointF(8.5, 16.5),
                    QPointF(14.5, 8.5),
                    QPointF(11, 8.5),
                ]
            )
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#15141f"), 0.8))
            p.setBrush(QColor("#f5d982"))
            p.drawPolygon(bolt)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # 雙條金黃水平紋飾
        def draw_gold_bars(x1: int, x2: int):
            if x2 - x1 < 6:
                return
            for y_base in (6, 11):
                p.setPen(QColor("#f6e7b2"))
                p.drawLine(x1, y_base, x2, y_base)
                p.setPen(QColor("#c4a75e"))
                p.drawLine(x1, y_base + 1, x2, y_base + 1)
                p.setPen(QColor("#695628"))
                p.drawLine(x1, y_base + 2, x2, y_base + 2)

        draw_gold_bars(left_start, text_left - 8)
        draw_gold_bars(text_right + 8, right_end)

        # 中央標題文字（附黑陰影）
        p.setPen(QColor("#0a0a14"))
        p.drawText(QRectF(1, 1, w, h - 1), Qt.AlignmentFlag.AlignCenter, self.title_text)
        p.setPen(QColor("#f4f6ff"))
        p.drawText(QRectF(0, 0, w, h - 1), Qt.AlignmentFlag.AlignCenter, self.title_text)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            self._drag_offset = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._drag_offset = None


class SpectrumWidget(QWidget):
    """經典 19 柱 Winamp 頻譜分析儀（附白色峰值落點與點擊切換示波器）。"""

    clicked = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("點擊切換頻譜／示波器模式")
        self.num_bars = 19
        self.bars = [0.0] * self.num_bars
        self.peaks = [0.0] * self.num_bars
        self.peak_hold = [0] * self.num_bars
        self.mode = "spectrum"  # 'spectrum' | 'oscilloscope'
        self.phase = 0.0
        self.active = False
        self.volume_factor = 0.85
        self.eq_weights = [1.0] * 10

    def set_eq_profile(self, enabled: bool, preamp: float, gains: List[float]):
        if not enabled:
            self.eq_weights = [1.0] * 10
            return
        self.eq_weights = [
            max(0.35, min(1.55, 1.0 + (g + preamp * 0.4) / 20.0)) for g in gains
        ]

    def tick(self, playing: bool, volume_ratio: float):
        self.active = playing
        self.volume_factor = max(0.2, volume_ratio)
        self.phase += 0.24 if playing else 0.04

        for i in range(self.num_bars):
            if playing:
                # 結合多頻率諧波與輕微隨機起伏，搭配 EQ 權重呈現生動頻譜
                eq_idx = min(9, int(i / self.num_bars * 10))
                w = self.eq_weights[eq_idx]
                base = (
                    0.46
                    + 0.28 * math.sin(self.phase * (1.2 + i * 0.17) + i * 0.7)
                    + 0.18 * math.cos(self.phase * (2.3 - i * 0.06) + i * 1.4)
                    + random.uniform(-0.18, 0.22)
                )
                # 低中頻略高、極高頻略收斂更像真實音樂頻譜
                rolloff = 1.05 - (i / self.num_bars) * 0.36
                target = max(0.05, min(1.0, base * rolloff * w * self.volume_factor))
            else:
                target = 0.0

            if target > self.bars[i]:
                self.bars[i] = self.bars[i] * 0.35 + target * 0.65
            else:
                self.bars[i] = max(0.0, self.bars[i] - 0.075)

            level = self.bars[i] * 11.0
            if level >= self.peaks[i]:
                self.peaks[i] = level
                self.peak_hold[i] = 10
            elif self.peak_hold[i] > 0:
                self.peak_hold[i] -= 1
            elif self.peaks[i] > 0:
                self.peaks[i] = max(0.0, self.peaks[i] - 0.38)

        self.update()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.mode = "oscilloscope" if self.mode == "spectrum" else "spectrum"
            self.clicked.emit()
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#000000"))

        # 深綠微掃描線
        p.setPen(QColor("#0a150e"))
        for y in range(2, h, 4):
            p.drawLine(0, y, w, y)

        if self.mode == "oscilloscope":
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#20ff20"), 1.5))
            path = QPainterPath()
            mid = h / 2.0
            for x in range(w):
                if self.active:
                    t = x / max(1, w) * 6.0 * math.pi + self.phase * 2.2
                    amp = (h * 0.36) * self.volume_factor * (0.75 + 0.25 * math.sin(self.phase * 1.7))
                    y = mid + math.sin(t) * amp * 0.65 + math.sin(t * 2.3 + 1.1) * amp * 0.35
                else:
                    y = mid
                if x == 0:
                    path.moveTo(x, y)
                else:
                    path.lineTo(x, y)
            p.drawPath(path)
            return

        # 19 柱分格頻譜
        gap = 2
        bar_w = max(3, (w - gap * (self.num_bars - 1) - 4) // self.num_bars)
        total_w = bar_w * self.num_bars + gap * (self.num_bars - 1)
        start_x = (w - total_w) // 2
        max_segs = 10
        seg_h = 2
        seg_gap = 1

        for i in range(self.num_bars):
            x = start_x + i * (bar_w + gap)
            level = int(round(self.bars[i] * max_segs))
            for s in range(level):
                y = h - 2 - (s + 1) * (seg_h + seg_gap)
                ratio = s / max(1, max_segs - 1)
                if ratio < 0.42:
                    color = QColor("#00e600")
                elif ratio < 0.65:
                    color = QColor("#a4f000")
                elif ratio < 0.82:
                    color = QColor("#ffd800")
                elif ratio < 0.92:
                    color = QColor("#ff7800")
                else:
                    color = QColor("#ff1c1c")
                p.fillRect(x, y, bar_w, seg_h, color)

            peak_seg = int(self.peaks[i])
            if peak_seg > 0:
                py = max(1, h - 2 - min(max_segs, peak_seg) * (seg_h + seg_gap) - 2)
                p.fillRect(x, py, bar_w, 2, QColor("#d6daee"))


class MarqueeWidget(QWidget):
    """黑底綠字跑馬燈顯示列。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(22)
        self._base_text = "Winamp Classic PyQt6 *** 拖曳 MP3 到視窗即可播放 ***"
        self._flash_text: Optional[str] = None
        self._flash_ticks = 0
        self._offset = 0.0

    def set_text(self, text: str):
        self._base_text = text
        self._offset = 0.0
        self.update()

    def flash(self, text: str, ticks: int = 38):
        self._flash_text = text
        self._flash_ticks = ticks
        self.update()

    def tick(self):
        if self._flash_ticks > 0:
            self._flash_ticks -= 1
            if self._flash_ticks == 0:
                self._flash_text = None
            self.update()
            return

        fm = self.fontMetrics()
        text_w = fm.horizontalAdvance(self._base_text)
        avail_w = self.width() - 10
        if text_w > avail_w:
            self._offset += 0.9
            if self._offset > text_w - avail_w + 36:
                self._offset = -18.0
            self.update()
        elif self._offset != 0.0:
            self._offset = 0.0
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#000000"))

        # 深凹邊框
        p.setPen(QColor("#0a0a12"))
        p.drawLine(0, 0, w - 1, 0)
        p.drawLine(0, 0, 0, h - 1)
        p.setPen(QColor("#535675"))
        p.drawLine(0, h - 1, w - 1, h - 1)
        p.drawLine(w - 1, 0, w - 1, h - 1)

        font = QFont("Tahoma", 9, QFont.Weight.Bold)
        p.setFont(font)
        p.setClipRect(4, 1, w - 8, h - 2)
        p.setPen(QColor("#00ee00"))

        text = self._flash_text if self._flash_text else self._base_text
        if self._flash_text:
            tx = 5
        else:
            fm = p.fontMetrics()
            overflow = max(0, fm.horizontalAdvance(text) - (w - 10))
            tx = 5 - max(0, min(overflow, int(self._offset)))

        p.drawText(tx, 0, max(w, 2000), h, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)


class EqCurveWidget(QWidget):
    """等化器頂部頻率響應曲線視窗。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.enabled_eq = True
        self.preamp = 0.0
        self.gains = [0.0] * 10

    def set_values(self, enabled: bool, preamp: float, gains: List[float]):
        self.enabled_eq = enabled
        self.preamp = preamp
        self.gains = list(gains)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0d101b"))

        # 深凹邊框
        p.setPen(QColor("#070810"))
        p.drawLine(0, 0, w - 1, 0)
        p.drawLine(0, 0, 0, h - 1)
        p.setPen(QColor("#525573"))
        p.drawLine(0, h - 1, w - 1, h - 1)
        p.drawLine(w - 1, 0, w - 1, h - 1)

        # 垂直格線與中線
        p.setPen(QColor("#252b44"))
        for i in range(1, 10):
            x = int(w * i / 10)
            p.drawLine(x, 1, x, h - 2)
        p.setPen(QColor("#384166"))
        p.drawLine(1, h // 2, w - 2, h // 2)

        # 平滑黃色響應曲線
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pad_x = 8.0
        step_x = (w - pad_x * 2) / 9.0
        pts = []
        for idx, g in enumerate(self.gains):
            eff = max(-12.0, min(12.0, g + self.preamp * 0.5)) if self.enabled_eq else 0.0
            y = h / 2.0 - (eff / 12.0) * (h * 0.38)
            pts.append(QPointF(pad_x + idx * step_x, y))

        path = QPainterPath(pts[0])
        for i in range(len(pts) - 1):
            mid = QPointF((pts[i].x() + pts[i + 1].x()) / 2.0, (pts[i].y() + pts[i + 1].y()) / 2.0)
            path.quadTo(pts[i], mid)
        path.lineTo(pts[-1])

        p.setPen(QPen(QColor("#f3da2e" if self.enabled_eq else "#5a6280"), 1.8))
        p.drawPath(path)


class RetroHSlider(QWidget):
    """自繪 Winamp 水平滑桿（支援 volume / balance / seek 三種經典樣式）。"""

    valueChanged = pyqtSignal(int)
    sliderMoved = pyqtSignal(int)
    sliderReleased = pyqtSignal(int)

    def __init__(self, style_mode: str, min_val: int, max_val: int, value: int, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.style_mode = style_mode
        self._min = min_val
        self._max = max_val
        self._val = value
        self._dragging = False
        self.setFixedHeight(16 if style_mode != "seek" else 17)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value(self) -> int:
        return self._val

    def setValue(self, val: int):
        clamped = max(self._min, min(self._max, int(val)))
        if clamped != self._val:
            self._val = clamped
            self.update()

    def _thumb_width(self) -> int:
        return 38 if self.style_mode == "seek" else 18

    def _pos_to_val(self, x: float) -> int:
        tw = self._thumb_width()
        usable = max(1.0, self.width() - tw)
        ratio = max(0.0, min(1.0, (x - tw / 2.0) / usable))
        return int(round(self._min + ratio * (self._max - self._min)))

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            new_val = self._pos_to_val(event.position().x())
            self._val = new_val
            self.update()
            self.valueChanged.emit(new_val)
            self.sliderMoved.emit(new_val)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging:
            new_val = self._pos_to_val(event.position().x())
            if new_val != self._val:
                self._val = new_val
                self.update()
                self.valueChanged.emit(new_val)
                self.sliderMoved.emit(new_val)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self._dragging:
            self._dragging = False
            self.sliderReleased.emit(self._val)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if self.style_mode == "balance":
            self._val = 0
            self.update()
            self.valueChanged.emit(0)

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        tw = self._thumb_width()
        track_h = 8 if self.style_mode == "seek" else 7
        ty = (h - track_h) // 2

        if self.style_mode == "volume":
            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, QColor("#16b822"))
            grad.setColorAt(0.52, QColor("#c8d918"))
            grad.setColorAt(0.82, QColor("#ef7e14"))
            grad.setColorAt(1.0, QColor("#e62e14"))
            p.fillRect(0, ty, w, track_h, grad)
        elif self.style_mode == "balance":
            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, QColor("#16b822"))
            grad.setColorAt(0.5, QColor("#28d228"))
            grad.setColorAt(1.0, QColor("#16b822"))
            p.fillRect(0, ty, w, track_h, grad)
        else:
            p.fillRect(0, ty, w, track_h, QColor("#0d0e16"))

        # 凹槽框
        p.setPen(QColor("#07070d"))
        p.drawLine(0, ty, w - 1, ty)
        p.drawLine(0, ty, 0, ty + track_h - 1)
        p.setPen(QColor("#545776"))
        p.drawLine(0, ty + track_h - 1, w - 1, ty + track_h - 1)
        p.drawLine(w - 1, ty, w - 1, ty + track_h - 1)

        # 計算滑塊位置
        span = max(1, self._max - self._min)
        ratio = (self._val - self._min) / span
        tx = int(round(ratio * (w - tw)))
        th = 13 if self.style_mode == "seek" else 13
        thumb_y = (h - th) // 2

        if self.style_mode == "seek":
            tgrad = QLinearGradient(0, thumb_y, 0, thumb_y + th)
            tgrad.setColorAt(0.0, QColor("#f9ecc0"))
            tgrad.setColorAt(0.55, QColor("#d2ba77"))
            tgrad.setColorAt(1.0, QColor("#9c8142"))
            p.fillRect(tx, thumb_y, tw, th, tgrad)
            p.setPen(QColor("#2b2210"))
            p.drawRect(tx, thumb_y, tw - 1, th - 1)
            p.setPen(QColor("#fffbe6"))
            p.drawLine(tx + 1, thumb_y + 1, tx + tw - 2, thumb_y + 1)
            p.drawLine(tx + 1, thumb_y + 1, tx + 1, thumb_y + th - 2)
        else:
            tgrad = QLinearGradient(0, thumb_y, 0, thumb_y + th)
            tgrad.setColorAt(0.0, QColor("#eef0f8"))
            tgrad.setColorAt(0.55, QColor("#b7bccf"))
            tgrad.setColorAt(1.0, QColor("#84899f"))
            p.fillRect(tx, thumb_y, tw, th, tgrad)
            p.setPen(QColor("#161824"))
            p.drawRect(tx, thumb_y, tw - 1, th - 1)
            p.setPen(QColor("#ffffff"))
            p.drawLine(tx + 1, thumb_y + 1, tx + tw - 2, thumb_y + 1)
            # 三道立體豎刻紋
            p.setPen(QColor("#52566d"))
            for dx in (5, 9, 13):
                p.drawLine(tx + dx, thumb_y + 3, tx + dx, thumb_y + th - 4)


class RetroVSlider(QWidget):
    """自繪 Winamp 等化器垂直金黃漸層滑桿（-12.0 ~ +12.0 dB）。"""

    valueChanged = pyqtSignal(float)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._val = 0.0
        self._dragging = False
        self._dimmed = False
        self.setFixedSize(20, 88)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def value(self) -> float:
        return self._val

    def setValue(self, val: float):
        clamped = max(-12.0, min(12.0, round(val * 2.0) / 2.0))
        if clamped != self._val:
            self._val = clamped
            self.update()

    def setDimmed(self, dimmed: bool):
        self._dimmed = dimmed
        self.update()

    def _y_to_val(self, y: float) -> float:
        th = 14
        usable = max(1.0, self.height() - th)
        ratio = 1.0 - max(0.0, min(1.0, (y - th / 2.0) / usable))
        raw = -12.0 + ratio * 24.0
        return round(raw * 2.0) / 2.0

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._val = self._y_to_val(event.position().y())
            self.update()
            self.valueChanged.emit(self._val)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging:
            new_val = self._y_to_val(event.position().y())
            if new_val != self._val:
                self._val = new_val
                self.update()
                self.valueChanged.emit(self._val)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._dragging = False

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        self._val = 0.0
        self.update()
        self.valueChanged.emit(0.0)

    def paintEvent(self, event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        track_w = 8
        tx = (w - track_w) // 2

        grad = QLinearGradient(0, 2, 0, h - 2)
        if self._dimmed:
            grad.setColorAt(0.0, QColor("#5d5642"))
            grad.setColorAt(0.5, QColor("#4d513e"))
            grad.setColorAt(1.0, QColor("#374436"))
        else:
            grad.setColorAt(0.0, QColor("#df3c16"))
            grad.setColorAt(0.28, QColor("#f5c81c"))
            grad.setColorAt(0.58, QColor("#e4d825"))
            grad.setColorAt(0.85, QColor("#7fd424"))
            grad.setColorAt(1.0, QColor("#2bb824"))

        p.fillRect(tx, 2, track_w, h - 4, grad)
        p.setPen(QColor("#0a0b12"))
        p.drawRect(tx, 2, track_w - 1, h - 5)

        # 滑塊
        tw, th = 15, 14
        ratio = (self._val + 12.0) / 24.0
        ty = int(round((1.0 - ratio) * (h - th)))
        bx = (w - tw) // 2

        tgrad = QLinearGradient(0, ty, 0, ty + th)
        tgrad.setColorAt(0.0, QColor("#eef1fa"))
        tgrad.setColorAt(0.45, QColor("#b7bccf"))
        tgrad.setColorAt(1.0, QColor("#878ca2"))
        p.fillRect(bx, ty, tw, th, tgrad)

        p.setPen(QColor("#161826"))
        p.drawRect(bx, ty, tw - 1, th - 1)
        p.setPen(QColor("#ffffff"))
        p.drawLine(bx + 1, ty + 1, bx + tw - 2, ty + 1)
        p.setPen(QColor("#43475e"))
        p.drawLine(bx + 2, ty + th // 2, bx + tw - 3, ty + th // 2)


class LightningBadge(QWidget):
    """右下角經典 Winamp 閃電徽章。"""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedSize(22, 22)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        bolt = QPolygonF(
            [
                QPointF(12.5, 2),
                QPointF(4.5, 12),
                QPointF(10.5, 12),
                QPointF(8.0, 20),
                QPointF(18.0, 9.5),
                QPointF(11.8, 9.5),
            ]
        )
        grad = QLinearGradient(4, 2, 18, 20)
        grad.setColorAt(0.0, QColor("#fff4b8"))
        grad.setColorAt(0.45, QColor("#f7b733"))
        grad.setColorAt(1.0, QColor("#c95b12"))
        p.setPen(QPen(QColor("#14121f"), 1.1))
        p.setBrush(QBrush(grad))
        p.drawPolygon(bolt)


class TransportButton(QPushButton):
    """自繪向量傳輸控制按鈕，避免 Windows 將媒體 Unicode 字元渲染成彩色 Emoji。"""

    def __init__(
        self,
        icon_kind: str,
        tooltip: str,
        width: int = 30,
        height: int = 24,
        mini: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__("", parent)
        self.icon_kind = icon_kind
        self.mini = mini
        self.setToolTip(tooltip)
        self.setFixedSize(width, height)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setObjectName("plMiniBtn" if mini else "ctrlBtn")

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        s = 3.5 if self.mini else 5.2

        if self.mini:
            fg = QColor("#fff2be" if self.underMouse() else "#d7c07c")
        else:
            fg = QColor("#2a2f44")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fg)

        if self.icon_kind == "play":
            poly = QPolygonF([QPointF(cx - s * 0.75, cy - s), QPointF(cx + s, cy), QPointF(cx - s * 0.75, cy + s)])
            p.drawPolygon(poly)
        elif self.icon_kind == "pause":
            bw = s * 0.55
            p.drawRect(QRectF(cx - s * 0.85, cy - s, bw, s * 2))
            p.drawRect(QRectF(cx + s * 0.3, cy - s, bw, s * 2))
        elif self.icon_kind == "stop":
            p.drawRect(QRectF(cx - s * 0.85, cy - s * 0.85, s * 1.7, s * 1.7))
        elif self.icon_kind == "prev":
            p.drawRect(QRectF(cx - s * 1.15, cy - s, s * 0.38, s * 2))
            p.drawPolygon(QPolygonF([QPointF(cx + s * 0.1, cy - s), QPointF(cx - s * 0.75, cy), QPointF(cx + s * 0.1, cy + s)]))
            p.drawPolygon(QPolygonF([QPointF(cx + s * 1.15, cy - s), QPointF(cx + s * 0.25, cy), QPointF(cx + s * 1.15, cy + s)]))
        elif self.icon_kind == "next":
            p.drawPolygon(QPolygonF([QPointF(cx - s * 1.15, cy - s), QPointF(cx - s * 0.25, cy), QPointF(cx - s * 1.15, cy + s)]))
            p.drawPolygon(QPolygonF([QPointF(cx - s * 0.1, cy - s), QPointF(cx + s * 0.75, cy), QPointF(cx - s * 0.1, cy + s)]))
            p.drawRect(QRectF(cx + s * 0.78, cy - s, s * 0.38, s * 2))
        elif self.icon_kind == "eject":
            p.drawPolygon(QPolygonF([QPointF(cx, cy - s * 0.95), QPointF(cx + s, cy + s * 0.2), QPointF(cx - s, cy + s * 0.2)]))
            p.drawRect(QRectF(cx - s, cy + s * 0.55, s * 2, s * 0.42))


class LedToggleButton(QPushButton):
    """經典 Winamp 左側帶亮綠 LED 小燈的切換按鈕（EQ / PL / ON / AUTO / SHUFFLE / REPEAT）。"""

    def __init__(self, text: str, parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        led_x = 4
        led_y = (self.height() - 5) // 2
        if self.isChecked():
            p.fillRect(led_x, led_y, 6, 5, QColor("#1cff1c"))
            p.setPen(QColor("#0a6e0a"))
            p.drawRect(led_x, led_y, 5, 4)
        else:
            p.fillRect(led_x, led_y, 6, 5, QColor("#253a28"))
            p.setPen(QColor("#141c18"))
            p.drawRect(led_x, led_y, 5, 4)


# ==================== 主視窗 ====================


class WinampClassicWindow(QWidget):
    """Winamp Classic 三層堆疊無邊框桌面播放器。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Winamp Classic")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowMinimizeButtonHint
        )
        self.setAcceptDrops(True)
        self.setFixedWidth(388)

        # 狀態
        self.playlist: List[TrackItem] = []
        self.current_index: int = -1
        self.shuffle_on: bool = False
        self.repeat_on: bool = True
        self.eq_enabled: bool = True
        self.eq_auto: bool = False
        self.show_remaining: bool = False
        self.is_seeking: bool = False
        self.always_on_top: bool = False
        self.lang: str = "en"
        self.band_sliders: List[RetroVSlider] = []

        # Qt6 音訊播放器
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.82)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)

        self._build_ui()
        self._apply_stylesheet()
        self._connect_signals()
        self._load_default_demo()

        # 動畫計時器（30fps 頻譜 + 跑馬燈）
        self.anim_timer = QTimer(self)
        self.anim_timer.setInterval(33)
        self.anim_timer.timeout.connect(self._on_anim_tick)
        self.anim_timer.start()

    # ---------- UI 建構 ----------
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 1. WINAMP 主播放器區塊
        self.main_panel = QFrame(self)
        self.main_panel.setObjectName("waPanel")
        main_v = QVBoxLayout(self.main_panel)
        main_v.setContentsMargins(0, 0, 0, 0)
        main_v.setSpacing(0)

        self.main_titlebar = TitleBarWidget(
            "WINAMP",
            show_bolt=True,
            buttons=[
                ("中", "切換繁體中文／英文介面", self.toggle_language, 19),
                ("_", "最小化", self.showMinimized, 13),
                ("▪", "切換視窗置頂", self._toggle_on_top, 13),
                ("×", "關閉", self.close, 13),
            ],
            parent=self.main_panel,
        )
        self.btn_lang = self.main_titlebar.findChildren(QPushButton, "miniWinBtn")[0]
        main_v.addWidget(self.main_titlebar)

        main_body = QWidget(self.main_panel)
        mb = QVBoxLayout(main_body)
        mb.setContentsMargins(9, 7, 9, 8)
        mb.setSpacing(7)

        # 上半區：左側 LCD + 右側跑馬燈/規格/滑桿
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        # 左側 LCD 盒
        lcd_frame = QFrame(main_body)
        lcd_frame.setObjectName("lcdFrame")
        lcd_frame.setFixedSize(142, 66)
        lcd_h = QHBoxLayout(lcd_frame)
        lcd_h.setContentsMargins(3, 3, 4, 3)
        lcd_h.setSpacing(3)

        clutter = QLabel("O\nA\nI\nD\nV", lcd_frame)
        clutter.setObjectName("clutterBar")
        clutter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        clutter.setFixedWidth(10)
        lcd_h.addWidget(clutter)

        lcd_right = QVBoxLayout()
        lcd_right.setContentsMargins(0, 0, 0, 0)
        lcd_right.setSpacing(2)

        time_row = QHBoxLayout()
        time_row.setContentsMargins(2, 0, 2, 0)
        time_row.setSpacing(4)

        self.lbl_status_glyph = QLabel("■", lcd_frame)
        self.lbl_status_glyph.setObjectName("statusGlyph")
        time_row.addWidget(self.lbl_status_glyph)

        self.btn_time = QPushButton("00:00", lcd_frame)
        self.btn_time.setObjectName("lcdTimeBtn")
        self.btn_time.setToolTip("點擊切換已播放／剩餘時間")
        self.btn_time.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_time.clicked.connect(self._toggle_time_mode)
        time_row.addWidget(self.btn_time, 1, Qt.AlignmentFlag.AlignRight)
        lcd_right.addLayout(time_row)

        self.spectrum = SpectrumWidget(lcd_frame)
        self.spectrum.clicked.connect(
            lambda: self.marquee.flash(
                f"VISUALIZER: {'OSCILLOSCOPE' if self.spectrum.mode == 'oscilloscope' else 'SPECTRUM'}"
            )
        )
        lcd_right.addWidget(self.spectrum)
        lcd_h.addLayout(lcd_right, 1)
        top_row.addWidget(lcd_frame)

        # 右側資訊欄
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(5)

        self.marquee = MarqueeWidget(main_body)
        right_col.addWidget(self.marquee)

        # kbps / kHz / mono / stereo
        specs_row = QHBoxLayout()
        specs_row.setContentsMargins(0, 0, 0, 0)
        specs_row.setSpacing(4)

        self.lbl_kbps = QLabel("128")
        self.lbl_kbps.setObjectName("specBox")
        self.lbl_kbps.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_kbps.setFixedSize(28, 17)
        specs_row.addWidget(self.lbl_kbps)

        u1 = QLabel("kbps")
        u1.setObjectName("specUnit")
        specs_row.addWidget(u1)
        specs_row.addSpacing(4)

        self.lbl_khz = QLabel("44")
        self.lbl_khz.setObjectName("specBox")
        self.lbl_khz.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_khz.setFixedSize(24, 17)
        specs_row.addWidget(self.lbl_khz)

        u2 = QLabel("kHz")
        u2.setObjectName("specUnit")
        specs_row.addWidget(u2)
        specs_row.addStretch(1)

        self.lbl_mono = QLabel("mono")
        self.lbl_mono.setObjectName("channelOff")
        specs_row.addWidget(self.lbl_mono)
        specs_row.addSpacing(4)

        self.lbl_stereo = QLabel("stereo")
        self.lbl_stereo.setObjectName("channelOn")
        specs_row.addWidget(self.lbl_stereo)
        right_col.addLayout(specs_row)

        # Volume / Balance / EQ / PL
        slider_row = QHBoxLayout()
        slider_row.setContentsMargins(0, 0, 0, 0)
        slider_row.setSpacing(5)

        self.vol_slider = RetroHSlider("volume", 0, 100, 82, main_body)
        self.vol_slider.setToolTip("音量")
        slider_row.addWidget(self.vol_slider, 16)

        self.bal_slider = RetroHSlider("balance", -100, 100, 0, main_body)
        self.bal_slider.setToolTip("左右聲道平衡（雙擊歸中）")
        slider_row.addWidget(self.bal_slider, 9)

        self.btn_toggle_eq = LedToggleButton("EQ", main_body)
        self.btn_toggle_eq.setObjectName("pillBtn")
        self.btn_toggle_eq.setChecked(True)
        self.btn_toggle_eq.setFixedSize(35, 18)
        slider_row.addWidget(self.btn_toggle_eq)

        self.btn_toggle_pl = LedToggleButton("PL", main_body)
        self.btn_toggle_pl.setObjectName("pillBtn")
        self.btn_toggle_pl.setChecked(True)
        self.btn_toggle_pl.setFixedSize(35, 18)
        slider_row.addWidget(self.btn_toggle_pl)

        right_col.addLayout(slider_row)
        top_row.addLayout(right_col, 1)
        mb.addLayout(top_row)

        # 進度條
        self.seek_slider = RetroHSlider("seek", 0, 1000, 0, main_body)
        self.seek_slider.setToolTip("播放進度條")
        mb.addWidget(self.seek_slider)

        # 底部傳輸按鈕列
        trans_row = QHBoxLayout()
        trans_row.setContentsMargins(0, 1, 0, 0)
        trans_row.setSpacing(6)

        ctrl_box = QHBoxLayout()
        ctrl_box.setSpacing(1)
        self.btn_prev = TransportButton("prev", "上一首 (Z)", parent=main_body)
        self.btn_play = TransportButton("play", "播放 (X)", parent=main_body)
        self.btn_pause = TransportButton("pause", "暫停 (C)", parent=main_body)
        self.btn_stop = TransportButton("stop", "停止 (V)", parent=main_body)
        self.btn_next = TransportButton("next", "下一首 (B)", parent=main_body)
        for b in (self.btn_prev, self.btn_play, self.btn_pause, self.btn_stop, self.btn_next):
            ctrl_box.addWidget(b)
        trans_row.addLayout(ctrl_box)

        self.btn_eject = TransportButton("eject", "開啟本機 MP3 檔案 (L)", width=28, height=22, parent=main_body)
        trans_row.addWidget(self.btn_eject)

        mode_box = QHBoxLayout()
        mode_box.setSpacing(2)
        self.btn_shuffle = LedToggleButton("SHUFFLE", main_body)
        self.btn_shuffle.setObjectName("modeBtn")
        self.btn_shuffle.setFixedSize(68, 21)

        self.btn_repeat = LedToggleButton("↻", main_body)
        self.btn_repeat.setObjectName("modeBtn")
        self.btn_repeat.setChecked(True)
        self.btn_repeat.setFixedSize(36, 21)

        mode_box.addWidget(self.btn_shuffle)
        mode_box.addWidget(self.btn_repeat)
        trans_row.addLayout(mode_box)

        trans_row.addStretch(1)
        trans_row.addWidget(LightningBadge(main_body))
        mb.addLayout(trans_row)

        main_v.addWidget(main_body)
        root.addWidget(self.main_panel)

        # 2. WINAMP EQUALIZER 區塊
        self.eq_panel = QFrame(self)
        self.eq_panel.setObjectName("waPanel")
        eq_v = QVBoxLayout(self.eq_panel)
        eq_v.setContentsMargins(0, 0, 0, 0)
        eq_v.setSpacing(0)

        self.eq_titlebar = TitleBarWidget(
            "WINAMP EQUALIZER",
            buttons=[("×", "隱藏等化器", lambda: self._set_eq_visible(False))],
            parent=self.eq_panel,
        )
        eq_v.addWidget(self.eq_titlebar)

        eq_body = QWidget(self.eq_panel)
        eb = QVBoxLayout(eq_body)
        eb.setContentsMargins(10, 8, 10, 9)
        eb.setSpacing(8)

        # EQ 頂列：ON / AUTO / 曲線圖 / PRESETS
        eq_top = QHBoxLayout()
        eq_top.setSpacing(5)

        self.btn_eq_on = LedToggleButton("ON", eq_body)
        self.btn_eq_on.setObjectName("pillBtn")
        self.btn_eq_on.setChecked(True)
        self.btn_eq_on.setFixedSize(38, 20)

        self.btn_eq_auto = LedToggleButton("AUTO", eq_body)
        self.btn_eq_auto.setObjectName("pillBtn")
        self.btn_eq_auto.setFixedSize(48, 20)

        self.eq_curve = EqCurveWidget(eq_body)

        self.btn_presets = QPushButton("PRESETS", eq_body)
        self.btn_presets.setObjectName("presetBtn")
        self.btn_presets.setFixedSize(58, 20)
        self.btn_presets.setCursor(Qt.CursorShape.PointingHandCursor)

        eq_top.addWidget(self.btn_eq_on)
        eq_top.addWidget(self.btn_eq_auto)
        eq_top.addWidget(self.eq_curve, 1)
        eq_top.addWidget(self.btn_presets)
        eb.addLayout(eq_top)

        # EQ 滑桿區
        eq_sliders_row = QHBoxLayout()
        eq_sliders_row.setSpacing(4)

        # Preamp
        pre_col = QVBoxLayout()
        pre_col.setSpacing(4)
        pre_col.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.preamp_slider = RetroVSlider(eq_body)
        self.lbl_preamp = QLabel("PREAMP")
        self.lbl_preamp.setObjectName("eqLabel")
        self.lbl_preamp.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pre_col.addWidget(self.preamp_slider, 0, Qt.AlignmentFlag.AlignHCenter)
        pre_col.addWidget(self.lbl_preamp)
        eq_sliders_row.addLayout(pre_col)

        # 刻度文字
        scale_col = QVBoxLayout()
        scale_col.setContentsMargins(2, 2, 2, 16)
        for txt in ("+12 db", "• 0 db", "-12 db"):
            lbl = QLabel(txt)
            lbl.setObjectName("eqScaleLabel")
            scale_col.addWidget(lbl)
            if txt != "-12 db":
                scale_col.addStretch(1)
        eq_sliders_row.addLayout(scale_col)

        # 10 段頻率滑桿
        for idx, (_hz, label_text) in enumerate(EQ_BANDS):
            col = QVBoxLayout()
            col.setSpacing(4)
            col.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            slider = RetroVSlider(eq_body)
            slider.valueChanged.connect(lambda val, i=idx, t=label_text: self._on_eq_band_changed(i, t, val))
            lbl = QLabel(label_text)
            lbl.setObjectName("eqLabel")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(slider, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(lbl)
            eq_sliders_row.addLayout(col)
            self.band_sliders.append(slider)

        eb.addLayout(eq_sliders_row)
        eq_v.addWidget(eq_body)
        root.addWidget(self.eq_panel)

        # 3. WINAMP PLAYLIST 區塊
        self.pl_panel = QFrame(self)
        self.pl_panel.setObjectName("waPanel")
        pl_v = QVBoxLayout(self.pl_panel)
        pl_v.setContentsMargins(0, 0, 0, 0)
        pl_v.setSpacing(0)

        self.pl_titlebar = TitleBarWidget(
            "WINAMP PLAYLIST",
            buttons=[("×", "隱藏播放清單", lambda: self._set_pl_visible(False))],
            parent=self.pl_panel,
        )
        pl_v.addWidget(self.pl_titlebar)

        pl_body = QWidget(self.pl_panel)
        pb = QVBoxLayout(pl_body)
        pb.setContentsMargins(8, 7, 8, 8)
        pb.setSpacing(7)

        self.list_widget = QListWidget(pl_body)
        self.list_widget.setObjectName("playlistBox")
        self.list_widget.setFixedHeight(196)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        pb.addWidget(self.list_widget)

        # 底部列：ADD / REM / SEL / MISC + 總時長/迷你鈕 + LIST OPTS
        pl_footer = QHBoxLayout()
        pl_footer.setSpacing(4)

        self.btn_add = self._make_pl_btn("ADD")
        self.btn_rem = self._make_pl_btn("REM")
        self.btn_sel = self._make_pl_btn("SEL")
        self.btn_misc = self._make_pl_btn("MISC")
        for b in (self.btn_add, self.btn_rem, self.btn_sel, self.btn_misc):
            pl_footer.addWidget(b)

        center_col = QVBoxLayout()
        center_col.setSpacing(3)

        self.lbl_total_time = QLabel("0:00/0:00")
        self.lbl_total_time.setObjectName("plTotalBox")
        self.lbl_total_time.setFixedHeight(15)
        center_col.addWidget(self.lbl_total_time)

        mini_row = QHBoxLayout()
        mini_row.setSpacing(2)
        for icon_kind, tip, fn in (
            ("prev", "上一首", self.prev_track),
            ("play", "播放", self.play_current),
            ("pause", "暫停", self.toggle_pause),
            ("stop", "停止", self.stop_playback),
            ("next", "下一首", self.next_track),
            ("eject", "開啟本機檔案", self.open_files_dialog),
        ):
            mb_btn = TransportButton(icon_kind, tip, width=14, height=13, mini=True, parent=pl_body)
            mb_btn.clicked.connect(fn)
            mini_row.addWidget(mb_btn)

        mini_row.addStretch(1)
        self.lbl_mini_time = QLabel("00:00")
        self.lbl_mini_time.setObjectName("plMiniTime")
        self.lbl_mini_time.setFixedHeight(13)
        mini_row.addWidget(self.lbl_mini_time)
        center_col.addLayout(mini_row)
        pl_footer.addLayout(center_col, 1)

        self.btn_list_opts = self._make_pl_btn("LIST\nOPTS", width=38)
        pl_footer.addWidget(self.btn_list_opts)

        pb.addLayout(pl_footer)
        pl_v.addWidget(pl_body)
        root.addWidget(self.pl_panel)

    def _make_ctrl_btn(self, text: str, tip: str, width: int = 30, height: int = 24) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("ctrlBtn")
        btn.setToolTip(tip)
        btn.setFixedSize(width, height)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _make_pl_btn(self, text: str, width: int = 34) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("plBtn")
        btn.setFixedSize(width, 28)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _apply_stylesheet(self):
        self.setStyleSheet(
            """
            QWidget {
                font-family: "Tahoma", "Segoe UI", "Microsoft JhengHei", sans-serif;
            }
            QFrame#waPanel {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #383854, stop:0.3 #27273d, stop:1 #1d1d30);
                border-top: 1px solid #6d6f90;
                border-left: 1px solid #6d6f90;
                border-right: 1px solid #0d0d17;
                border-bottom: 1px solid #0d0d17;
            }
            QFrame#lcdFrame {
                background-color: #000000;
                border-top: 1px solid #0b0b12;
                border-left: 1px solid #0b0b12;
                border-right: 1px solid #535675;
                border-bottom: 1px solid #535675;
            }
            QLabel#clutterBar {
                color: #5d637e;
                font-size: 7px;
                font-weight: bold;
                border-right: 1px solid #1b1e2e;
            }
            QLabel#statusGlyph {
                color: #00ea00;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#lcdTimeBtn {
                background: transparent;
                border: none;
                color: #24ff24;
                font-family: "Consolas", "Lucida Console", monospace;
                font-size: 18px;
                font-weight: bold;
                padding: 0px;
            }
            QLabel#specBox {
                background-color: #000000;
                color: #00ea00;
                font-family: "Consolas", monospace;
                font-size: 10px;
                font-weight: bold;
                border-top: 1px solid #0a0a12;
                border-left: 1px solid #0a0a12;
                border-right: 1px solid #515472;
                border-bottom: 1px solid #515472;
            }
            QLabel#specUnit {
                color: #c5c8da;
                font-size: 9px;
            }
            QLabel#channelOff {
                color: #5b6078;
                font-size: 9px;
                font-weight: bold;
            }
            QLabel#channelOn {
                color: #24ff24;
                font-size: 9px;
                font-weight: bold;
            }
            QPushButton#miniWinBtn {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #dcdeea, stop:1 #8d91a8);
                border: 1px solid #161724;
                color: #161826;
                font-size: 8px;
                font-weight: bold;
                padding: 0px;
            }
            QPushButton#miniWinBtn:pressed {
                background: #878ba2;
            }
            QPushButton#ctrlBtn {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #eff1f8, stop:0.55 #c6cad8, stop:1 #969bb2);
                border-top: 1px solid #ffffff;
                border-left: 1px solid #ffffff;
                border-right: 1px solid #171928;
                border-bottom: 1px solid #171928;
                color: #272c40;
                font-size: 11px;
                font-weight: bold;
            }
            QPushButton#ctrlBtn:pressed {
                background: #9fa4ba;
                border-top: 1px solid #35384c;
                border-left: 1px solid #35384c;
            }
            QPushButton#pillBtn, QPushButton#modeBtn {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #eff1f8, stop:0.55 #c6cad8, stop:1 #9499af);
                border-top: 1px solid #ffffff;
                border-left: 1px solid #ffffff;
                border-right: 1px solid #161826;
                border-bottom: 1px solid #161826;
                color: #1c2032;
                font-size: 8px;
                font-weight: bold;
                padding: 0px 3px 0px 11px;
            }
            QPushButton#presetBtn {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #eff1f8, stop:0.55 #c6cad8, stop:1 #9499af);
                border-top: 1px solid #ffffff;
                border-left: 1px solid #ffffff;
                border-right: 1px solid #161826;
                border-bottom: 1px solid #161826;
                color: #1c2032;
                font-size: 8px;
                font-weight: bold;
                padding: 0px 4px;
            }
            QPushButton#plBtn {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #eff1f8, stop:0.55 #c4c8d8, stop:1 #9398ae);
                border-top: 1px solid #ffffff;
                border-left: 1px solid #ffffff;
                border-right: 1px solid #141522;
                border-bottom: 1px solid #141522;
                color: #1c2030;
                font-size: 8px;
                font-weight: bold;
                padding: 0px 2px;
            }
            QPushButton#plBtn:pressed {
                background: #9ca1b7;
            }
            QLabel#eqLabel {
                color: #cfd3e6;
                font-size: 8px;
                font-weight: bold;
            }
            QLabel#eqScaleLabel {
                color: #e7c260;
                font-size: 8px;
                font-weight: bold;
            }
            QListWidget#playlistBox {
                background-color: #000000;
                color: #00e600;
                border-top: 1px solid #090912;
                border-left: 1px solid #090912;
                border-right: 1px solid #555878;
                border-bottom: 1px solid #555878;
                font-family: "Tahoma", "Microsoft JhengHei", sans-serif;
                font-size: 11px;
                padding: 3px;
                outline: none;
            }
            QListWidget#playlistBox::item {
                padding: 2px 4px;
            }
            QListWidget#playlistBox::item:selected {
                background-color: #0000c6;
                color: #ffffff;
            }
            QScrollBar:vertical {
                background: #181a28;
                width: 11px;
                border: 1px solid #0d0e17;
            }
            QScrollBar::handle:vertical {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #f6e7b2, stop:0.5 #cbb06a, stop:1 #8d7438);
                border: 1px solid #2b2210;
                min-height: 22px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QLabel#plTotalBox, QLabel#plMiniTime {
                background-color: #000000;
                color: #00e600;
                font-family: "Consolas", monospace;
                font-size: 9px;
                padding: 0px 4px;
                border-top: 1px solid #090912;
                border-left: 1px solid #090912;
                border-right: 1px solid #525573;
                border-bottom: 1px solid #525573;
            }
            QPushButton#plMiniBtn {
                background: transparent;
                border: none;
                color: #d7c07c;
                font-size: 9px;
                padding: 0px;
            }
            QPushButton#plMiniBtn:hover {
                color: #fff2be;
            }
            QMenu {
                background-color: #1d1f31;
                color: #edf1ff;
                border: 1px solid #8a8fb2;
                padding: 3px;
            }
            QMenu::item {
                padding: 5px 14px;
                font-size: 11px;
            }
            QMenu::item:selected {
                background-color: #0000c6;
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background: #414566;
                margin: 3px 6px;
            }
            """
        )

    # ---------- 訊號連接 ----------
    def _connect_signals(self):
        self.btn_prev.clicked.connect(self.prev_track)
        self.btn_play.clicked.connect(self.play_current)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_stop.clicked.connect(self.stop_playback)
        self.btn_next.clicked.connect(self.next_track)
        self.btn_eject.clicked.connect(self.open_files_dialog)

        self.btn_shuffle.toggled.connect(self._on_shuffle_toggled)
        self.btn_repeat.toggled.connect(self._on_repeat_toggled)
        self.btn_toggle_eq.toggled.connect(self._set_eq_visible)
        self.btn_toggle_pl.toggled.connect(self._set_pl_visible)

        self.vol_slider.valueChanged.connect(self._on_volume_changed)
        self.bal_slider.valueChanged.connect(self._on_balance_changed)
        self.seek_slider.sliderMoved.connect(self._on_seek_moved)
        self.seek_slider.sliderReleased.connect(self._on_seek_released)

        self.btn_eq_on.toggled.connect(self._on_eq_on_toggled)
        self.btn_eq_auto.toggled.connect(self._on_eq_auto_toggled)
        self.preamp_slider.valueChanged.connect(self._on_preamp_changed)
        self.btn_presets.clicked.connect(self._show_presets_menu)

        self.btn_add.clicked.connect(self._show_add_menu)
        self.btn_rem.clicked.connect(self._show_rem_menu)
        self.btn_sel.clicked.connect(self._show_sel_menu)
        self.btn_misc.clicked.connect(self._show_misc_menu)
        self.btn_list_opts.clicked.connect(self._show_opts_menu)

        self.list_widget.itemDoubleClicked.connect(self._on_playlist_double_click)

        # QMediaPlayer 訊號
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.playbackStateChanged.connect(self._on_playback_state_changed)
        self.player.mediaStatusChanged.connect(self._on_media_status_changed)

    # ---------- 預設示範清單 ----------
    def _load_default_demo(self):
        demo_path = ensure_demo_wav_file()
        self.playlist = [
            TrackItem(demo_path, "Winamp Classic - Synthwave Demo (內建試聽)", 16.0, 192, 44, 2, True),
            TrackItem(demo_path, "拖曳本機 MP3 或資料夾進視窗即可播放", 16.0, 128, 48, 2, True),
            TrackItem(demo_path, "Crusher-P - Echo (Demo Synth)", 16.0, 128, 48, 2, True),
            TrackItem(demo_path, "M83 - Midnight City (Demo Synth)", 16.0, 320, 44, 2, True),
        ]
        self.current_index = 0
        self._refresh_playlist_ui()
        self._update_track_display()

    # ---------- 播放控制 ----------
    def play_index(self, idx: int):
        if not self.playlist:
            self.open_files_dialog()
            return
        idx = max(0, min(len(self.playlist) - 1, idx))
        self.current_index = idx
        track = self.playlist[idx]
        self.player.setSource(QUrl.fromLocalFile(track.path))
        self.player.play()
        self._refresh_playlist_ui()
        self._update_track_display()

    def play_current(self):
        if not self.playlist:
            self.open_files_dialog()
            return
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PausedState:
            self.player.play()
            return
        target = self.current_index if self.current_index >= 0 else 0
        self.play_index(target)

    def toggle_pause(self):
        state = self.player.playbackState()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        elif state == QMediaPlayer.PlaybackState.PausedState:
            self.player.play()

    def stop_playback(self):
        self.player.stop()
        self.seek_slider.setValue(0)
        self._update_time_labels(0.0, self._current_duration())

    def next_track(self):
        if not self.playlist:
            return
        if self.shuffle_on and len(self.playlist) > 1:
            choices = [i for i in range(len(self.playlist)) if i != self.current_index]
            self.play_index(random.choice(choices))
            return
        nxt = self.current_index + 1
        if nxt >= len(self.playlist):
            if self.repeat_on:
                nxt = 0
            else:
                self.stop_playback()
                return
        self.play_index(nxt)

    def prev_track(self):
        if not self.playlist:
            return
        if self.player.position() > 3000:
            self.player.setPosition(0)
            return
        prv = self.current_index - 1
        if prv < 0:
            prv = len(self.playlist) - 1 if self.repeat_on else 0
        self.play_index(prv)

    def _current_duration(self) -> float:
        dur_ms = self.player.duration()
        if dur_ms > 0:
            return dur_ms / 1000.0
        if 0 <= self.current_index < len(self.playlist):
            return self.playlist[self.current_index].duration
        return 0.0

    # ---------- 檔案與資料夾匯入 ----------
    def add_paths(self, paths: List[str], replace_demo_first: bool = True):
        collected: List[str] = []
        for raw in paths:
            p = Path(raw)
            if p.is_dir():
                for root_dir, _dirs, files in os.walk(p):
                    for fn in sorted(files):
                        fp = Path(root_dir) / fn
                        if fp.suffix.lower() in AUDIO_EXTENSIONS:
                            collected.append(str(fp))
            elif p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS:
                collected.append(str(p))

        if not collected:
            self.marquee.flash("*** 未找到支援的音訊檔案 (MP3/WAV/FLAC/OGG/M4A) ***", 55)
            return

        only_demo = replace_demo_first and self.playlist and all(t.is_demo for t in self.playlist)
        if only_demo:
            self.stop_playback()
            self.playlist.clear()
            self.current_index = -1

        start_idx = len(self.playlist)
        for fp in collected:
            self.playlist.append(read_audio_metadata(fp))

        self._refresh_playlist_ui()
        self.marquee.flash(f"*** 已載入 {len(collected)} 首本機曲目 ***", 48)
        if only_demo or self.current_index < 0:
            self.play_index(start_idx)

    def open_files_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "選擇本機音訊檔案",
            "",
            "音訊檔案 (*.mp3 *.wav *.ogg *.flac *.m4a *.aac);;所有檔案 (*.*)",
        )
        if files:
            self.add_paths(files, replace_demo_first=True)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "選擇音樂資料夾")
        if folder:
            self.add_paths([folder], replace_demo_first=True)

    # ---------- 拖放支援 ----------
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.add_paths(paths, replace_demo_first=True)
            event.acceptProposedAction()

    # ---------- 播放清單更新與選單 ----------
    def _refresh_playlist_ui(self):
        self.list_widget.clear()
        total_sec = 0.0
        for idx, track in enumerate(self.playlist):
            total_sec += max(0.0, track.duration)
            dur_txt = format_duration(track.duration) if track.duration > 0 else "--:--"
            row_widget = QWidget()
            row_h = QHBoxLayout(row_widget)
            row_h.setContentsMargins(2, 0, 2, 0)
            row_h.setSpacing(6)

            is_cur = idx == self.current_index
            color = "#ffffff" if is_cur else "#00e600"
            weight = "bold" if is_cur else "normal"

            lbl_title = QLabel(f"{idx + 1}. {track.title}")
            lbl_title.setStyleSheet(f"color: {color}; font-weight: {weight}; background: transparent;")
            lbl_dur = QLabel(dur_txt)
            lbl_dur.setStyleSheet(
                f"color: {color}; font-weight: {weight}; font-family: Consolas, monospace; background: transparent;"
            )
            row_h.addWidget(lbl_title, 1)
            row_h.addWidget(lbl_dur, 0)

            item = QListWidgetItem(self.list_widget)
            item.setSizeHint(row_widget.sizeHint())
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, row_widget)

        cur_dur = self.playlist[self.current_index].duration if 0 <= self.current_index < len(self.playlist) else 0.0
        self.lbl_total_time.setText(f"{format_duration(cur_dur)}/{format_duration(total_sec)}")

    def _update_track_display(self):
        if 0 <= self.current_index < len(self.playlist):
            t = self.playlist[self.current_index]
            dur_str = f" ({format_duration(t.duration)})" if t.duration > 0 else ""
            self.marquee.set_text(f"{self.current_index + 1}. {t.title}{dur_str}")
            self.lbl_kbps.setText(str(t.bitrate))
            self.lbl_khz.setText(str(t.sample_rate))
            is_stereo = t.channels >= 2
            self.lbl_mono.setObjectName("channelOff" if is_stereo else "channelOn")
            self.lbl_stereo.setObjectName("channelOn" if is_stereo else "channelOff")
            self.lbl_mono.style().unpolish(self.lbl_mono)
            self.lbl_mono.style().polish(self.lbl_mono)
            self.lbl_stereo.style().unpolish(self.lbl_stereo)
            self.lbl_stereo.style().polish(self.lbl_stereo)
        else:
            self.marquee.set_text("Winamp Classic *** 拖曳本機 MP3 到視窗即可播放 ***")
            self.lbl_kbps.setText("---")
            self.lbl_khz.setText("--")

    def _update_time_labels(self, pos_sec: float, dur_sec: float):
        if self.show_remaining and dur_sec > 0:
            rem = max(0.0, dur_sec - pos_sec)
            txt = format_lcd_time(rem, negative=True)
        else:
            txt = format_lcd_time(pos_sec, negative=False)
        self.btn_time.setText(txt)
        self.lbl_mini_time.setText(txt)

    def _on_playlist_double_click(self, item: QListWidgetItem):
        row = self.list_widget.row(item)
        if row >= 0:
            self.play_index(row)

    # ---------- 彈出選單 ----------
    def _popup_menu(self, anchor: QWidget, items: List[tuple]):
        menu = QMenu(self)
        for entry in items:
            if entry is None:
                menu.addSeparator()
                continue
            label, callback = entry
            act = QAction(label, menu)
            act.triggered.connect(callback)
            menu.addAction(act)
        menu.exec(anchor.mapToGlobal(QPoint(0, anchor.height())))

    def _show_presets_menu(self):
        items = [(name, lambda _=False, n=name: self.apply_eq_preset(n)) for name in EQ_PRESETS]
        self._popup_menu(self.btn_presets, items)

    def apply_eq_preset(self, name: str):
        preamp, bands = EQ_PRESETS[name]
        self.preamp_slider.setValue(preamp)
        for s, val in zip(self.band_sliders, bands):
            s.setValue(float(val))
        self._sync_eq_visuals()
        self.marquee.flash(f"EQ PRESET: {name}")

    def _show_add_menu(self):
        self._popup_menu(
            self.btn_add,
            [
                ("加入本機 MP3 檔案…", self.open_files_dialog),
                ("加入本機音樂資料夾…", self.open_folder_dialog),
                None,
                ("加入內建示範音軌", self._append_demo_track),
            ],
        )

    def _append_demo_track(self):
        demo_path = ensure_demo_wav_file()
        self.playlist.append(
            TrackItem(demo_path, "Winamp Classic - Synthwave Demo (內建試聽)", 16.0, 192, 44, 2, True)
        )
        self._refresh_playlist_ui()

    def _show_rem_menu(self):
        self._popup_menu(
            self.btn_rem,
            [
                ("移除已選取曲目", self._remove_selected),
                ("只保留已選取曲目", self._crop_selected),
                None,
                ("清空整個播放清單", self._clear_all),
            ],
        )

    def _remove_selected(self):
        rows = sorted({idx.row() for idx in self.list_widget.selectedIndexes()}, reverse=True)
        if not rows:
            return
        cur_track = self.playlist[self.current_index] if 0 <= self.current_index < len(self.playlist) else None
        for r in rows:
            self.playlist.pop(r)
        if cur_track in self.playlist:
            self.current_index = self.playlist.index(cur_track)
        else:
            self.current_index = -1
            self.stop_playback()
        self._refresh_playlist_ui()
        self._update_track_display()

    def _crop_selected(self):
        rows = sorted({idx.row() for idx in self.list_widget.selectedIndexes()})
        if not rows:
            return
        cur_track = self.playlist[self.current_index] if 0 <= self.current_index < len(self.playlist) else None
        self.playlist = [self.playlist[r] for r in rows]
        if cur_track in self.playlist:
            self.current_index = self.playlist.index(cur_track)
        else:
            self.current_index = -1
            self.stop_playback()
        self._refresh_playlist_ui()
        self._update_track_display()

    def _clear_all(self):
        self.stop_playback()
        self.playlist.clear()
        self.current_index = -1
        self._refresh_playlist_ui()
        self._update_track_display()

    def _show_sel_menu(self):
        self._popup_menu(
            self.btn_sel,
            [
                ("全部選取", self.list_widget.selectAll),
                ("取消選取", self.list_widget.clearSelection),
                ("反向選取", self._invert_selection),
            ],
        )

    def _invert_selection(self):
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            item.setSelected(not item.isSelected())

    def _show_misc_menu(self):
        self._popup_menu(
            self.btn_misc,
            [
                ("依名稱排序 (A → Z)", lambda: self._reorder_playlist("sort")),
                ("反轉清單順序", lambda: self._reorder_playlist("reverse")),
                ("隨機打亂清單", lambda: self._reorder_playlist("shuffle")),
            ],
        )

    def _reorder_playlist(self, mode: str):
        if not self.playlist:
            return
        cur_track = self.playlist[self.current_index] if 0 <= self.current_index < len(self.playlist) else None
        if mode == "sort":
            self.playlist.sort(key=lambda t: t.title.lower())
        elif mode == "reverse":
            self.playlist.reverse()
        elif mode == "shuffle":
            random.shuffle(self.playlist)
        if cur_track in self.playlist:
            self.current_index = self.playlist.index(cur_track)
        self._refresh_playlist_ui()

    def _show_opts_menu(self):
        self._popup_menu(
            self.btn_list_opts,
            [
                ("匯出 M3U 播放清單…", self._export_m3u),
                ("恢復預設示範清單", self._reset_demo),
            ],
        )

    def _export_m3u(self):
        if not self.playlist:
            return
        out_path, _ = QFileDialog.getSaveFileName(self, "匯出 M3U 清單", "winamp_playlist.m3u", "M3U 清單 (*.m3u)")
        if not out_path:
            return
        lines = ["#EXTM3U"]
        for t in self.playlist:
            lines.append(f"#EXTINF:{int(t.duration)},{t.title}")
            lines.append(t.path)
        Path(out_path).write_text("\n".join(lines), encoding="utf-8")
        self.marquee.flash("*** 已匯出 M3U 播放清單 ***", 45)

    def _reset_demo(self):
        self.stop_playback()
        self._load_default_demo()

    # ---------- 互動回呼 ----------
    def toggle_language(self):
        self.apply_language("zh" if self.lang == "en" else "en", announce=True)

    def apply_language(self, lang: str, announce: bool = False):
        self.lang = "zh" if lang == "zh" else "en"
        if self.lang == "zh":
            self.btn_lang.setText("EN")
            self.main_titlebar.set_title("經典音樂播放器")
            self.eq_titlebar.set_title("等化器")
            self.pl_titlebar.set_title("播放清單")
            self.lbl_mono.setText("單聲道")
            self.lbl_stereo.setText("立體聲")
            self.btn_toggle_eq.setText("等化")
            self.btn_toggle_pl.setText("清單")
            self.btn_shuffle.setText("隨機播放")
            self.btn_eq_on.setText("開啟")
            self.btn_eq_auto.setText("自動")
            self.btn_presets.setText("預設組")
            self.lbl_preamp.setText("前級")
            self.btn_add.setText("加入")
            self.btn_rem.setText("移除")
            self.btn_sel.setText("選取")
            self.btn_misc.setText("雜項")
            self.btn_list_opts.setText("清單\n選項")
            if announce:
                self.marquee.flash("*** 已切換為繁體中文介面 ***", 45)
        else:
            self.btn_lang.setText("中")
            self.main_titlebar.set_title("WINAMP")
            self.eq_titlebar.set_title("WINAMP EQUALIZER")
            self.pl_titlebar.set_title("WINAMP PLAYLIST")
            self.lbl_mono.setText("mono")
            self.lbl_stereo.setText("stereo")
            self.btn_toggle_eq.setText("EQ")
            self.btn_toggle_pl.setText("PL")
            self.btn_shuffle.setText("SHUFFLE")
            self.btn_eq_on.setText("ON")
            self.btn_eq_auto.setText("AUTO")
            self.btn_presets.setText("PRESETS")
            self.lbl_preamp.setText("PREAMP")
            self.btn_add.setText("ADD")
            self.btn_rem.setText("REM")
            self.btn_sel.setText("SEL")
            self.btn_misc.setText("MISC")
            self.btn_list_opts.setText("LIST\nOPTS")
            if announce:
                self.marquee.flash("*** 已切換為經典英文介面 (Classic EN) ***", 45)

    def _toggle_on_top(self):
        self.always_on_top = not self.always_on_top
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.always_on_top)
        self.show()
        self.marquee.flash(f"ALWAYS ON TOP: {'ON' if self.always_on_top else 'OFF'}")

    def _toggle_time_mode(self):
        self.show_remaining = not self.show_remaining
        self._update_time_labels(self.player.position() / 1000.0, self._current_duration())

    def _on_shuffle_toggled(self, checked: bool):
        self.shuffle_on = checked
        self.marquee.flash(f"SHUFFLE: {'ON' if checked else 'OFF'}")

    def _on_repeat_toggled(self, checked: bool):
        self.repeat_on = checked
        self.marquee.flash(f"REPEAT: {'ON' if checked else 'OFF'}")

    def _set_eq_visible(self, visible: bool):
        self.eq_panel.setVisible(visible)
        self.btn_toggle_eq.blockSignals(True)
        self.btn_toggle_eq.setChecked(visible)
        self.btn_toggle_eq.blockSignals(False)
        self.adjustSize()

    def _set_pl_visible(self, visible: bool):
        self.pl_panel.setVisible(visible)
        self.btn_toggle_pl.blockSignals(True)
        self.btn_toggle_pl.setChecked(visible)
        self.btn_toggle_pl.blockSignals(False)
        self.adjustSize()

    def _on_volume_changed(self, val: int):
        self.audio_output.setVolume(val / 100.0)
        self.marquee.flash(f"VOLUME: {val}%", 28)

    def _on_balance_changed(self, val: int):
        label = "CENTER" if val == 0 else (f"{abs(val)}% LEFT" if val < 0 else f"{val}% RIGHT")
        self.marquee.flash(f"BALANCE: {label}", 28)

    def _on_seek_moved(self, val: int):
        self.is_seeking = True
        dur = self._current_duration()
        if dur > 0:
            target = (val / 1000.0) * dur
            self._update_time_labels(target, dur)
            self.marquee.flash(f"SEEK TO: {format_duration(target)} / {format_duration(dur)}", 20)

    def _on_seek_released(self, val: int):
        dur_ms = self.player.duration()
        if dur_ms > 0:
            self.player.setPosition(int(dur_ms * (val / 1000.0)))
        self.is_seeking = False

    def _on_eq_on_toggled(self, checked: bool):
        self.eq_enabled = checked
        self.preamp_slider.setDimmed(not checked)
        for s in self.band_sliders:
            s.setDimmed(not checked)
        self._sync_eq_visuals()
        self.marquee.flash(f"EQUALIZER: {'ON' if checked else 'OFF'}")

    def _on_eq_auto_toggled(self, checked: bool):
        self.eq_auto = checked
        self.marquee.flash(f"EQ AUTO: {'ON' if checked else 'OFF'}")

    def _on_preamp_changed(self, val: float):
        self._sync_eq_visuals()
        sign = "+" if val > 0 else ""
        self.marquee.flash(f"PREAMP: {sign}{val:.1f} dB", 28)

    def _on_eq_band_changed(self, _idx: int, label: str, val: float):
        self._sync_eq_visuals()
        sign = "+" if val > 0 else ""
        self.marquee.flash(f"EQ {label} Hz: {sign}{val:.1f} dB", 28)

    def _sync_eq_visuals(self):
        gains = [s.value() for s in self.band_sliders]
        preamp = self.preamp_slider.value()
        self.eq_curve.set_values(self.eq_enabled, preamp, gains)
        self.spectrum.set_eq_profile(self.eq_enabled, preamp, gains)

    # ---------- 媒體播放器回呼 ----------
    def _on_position_changed(self, pos_ms: int):
        dur_ms = self.player.duration()
        if not self.is_seeking and dur_ms > 0:
            self.seek_slider.setValue(int(round(pos_ms / dur_ms * 1000)))
        self._update_time_labels(pos_ms / 1000.0, dur_ms / 1000.0 if dur_ms > 0 else self._current_duration())

    def _on_duration_changed(self, dur_ms: int):
        if dur_ms > 0 and 0 <= self.current_index < len(self.playlist):
            t = self.playlist[self.current_index]
            if abs(t.duration - dur_ms / 1000.0) > 0.5:
                t.duration = dur_ms / 1000.0
                self._refresh_playlist_ui()
                self._update_track_display()

    def _on_playback_state_changed(self, state: QMediaPlayer.PlaybackState):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.lbl_status_glyph.setText("▶")
        elif state == QMediaPlayer.PlaybackState.PausedState:
            self.lbl_status_glyph.setText("❚❚")
        else:
            self.lbl_status_glyph.setText("■")

    def _on_media_status_changed(self, status: QMediaPlayer.MediaStatus):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.next_track()

    def _on_anim_tick(self):
        playing = self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        self.spectrum.tick(playing, self.vol_slider.value() / 100.0)
        self.marquee.tick()

    # ---------- 鍵盤快捷鍵 ----------
    def keyPressEvent(self, event: QKeyEvent):
        key = event.key()
        if key == Qt.Key.Key_Z:
            self.prev_track()
        elif key == Qt.Key.Key_X:
            self.play_current()
        elif key == Qt.Key.Key_C:
            self.toggle_pause()
        elif key == Qt.Key.Key_V:
            self.stop_playback()
        elif key == Qt.Key.Key_B:
            self.next_track()
        elif key == Qt.Key.Key_L:
            self.open_files_dialog()
        elif key == Qt.Key.Key_S:
            self.btn_shuffle.toggle()
        elif key == Qt.Key.Key_R:
            self.btn_repeat.toggle()
        elif key == Qt.Key.Key_Space:
            if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                self.toggle_pause()
            else:
                self.play_current()
        elif key == Qt.Key.Key_Delete:
            self._remove_selected()
        else:
            super().keyPressEvent(event)


def main():
    app = QApplication(sys.argv)
    win = WinampClassicWindow()
    win.show()

    # 若以命令列參數傳入 MP3 檔案（支援 Windows 右鍵／拖曳到 exe 上開啟）
    extra_paths = [arg for arg in sys.argv[1:] if not arg.startswith("--") and os.path.exists(arg)]
    if extra_paths:
        win.add_paths(extra_paths, replace_demo_first=True)

    # 測試截圖模式：--screenshot <output.png>（可附加 --zh 截中文版）
    if "--screenshot" in sys.argv:
        idx = sys.argv.index("--screenshot")
        if idx + 1 < len(sys.argv):
            out_file = sys.argv[idx + 1]
            if "--zh" in sys.argv:
                win.apply_language("zh", announce=False)
            win.apply_eq_preset("Rock（搖滾）")
            win.lbl_status_glyph.setText("▶")
            win.btn_time.setText("01:51")
            win.lbl_mini_time.setText("01:51")
            win.seek_slider.setValue(460)
            for _ in range(18):
                win.spectrum.tick(True, 0.85)

            def capture_and_quit():
                win.grab().save(out_file)
                app.quit()

            QTimer.singleShot(250, capture_and_quit)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
