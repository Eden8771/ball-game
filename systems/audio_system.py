"""
弹球游戏 v5.0 - 程序化音效系统

设计要点：
- 零外部音频文件，全部由 numpy 实时合成后缓存为 pygame.Sound
- 所有固定音色在启动时预生成，运行期零合成开销
- 连击音高按 C 大调五声音阶动态生成（懒加载 + 缓存）
- 音频初始化失败时静默降级为无声，绝不影响游戏运行
- 同音效 25ms 内去重，防止高频碰撞爆音
"""

import numpy as np
import pygame


class AudioSystem:
    """程序化合成音效引擎"""

    SAMPLE_RATE = 44100
    # C 大调五声音阶（宫商角徵羽）：任意相邻音都和谐，
    # 连击递增时形成自然的旋律上行，是节奏类正反馈的最有效手段
    PENTATONIC = [261.63, 293.66, 329.63, 392.00, 440.00]   # C4 D4 E4 G4 A4
    COMBO_PITCH_CAP_HZ = 1760.0        # 封顶 A6，避免持续高频引起听觉疲劳
    DEDUP_MS = 25                      # 同音效去重窗口

    def __init__(self, enabled=True, volume=0.6):
        self.enabled = enabled
        self.volume = max(0.0, min(1.0, float(volume)))
        self.available = False
        self._sounds = {}
        self._last_play = {}

        if not enabled:
            return
        try:
            # 必须在 mixer.init() 之前 pre_init，否则采样率不生效
            if not pygame.mixer.get_init():
                pygame.mixer.pre_init(self.SAMPLE_RATE, -16, 1, 512)
                pygame.mixer.init()
            self.available = True
        except Exception:
            self.available = False
            return

        try:
            self._build_all()
        except Exception:
            # 合成失败同样降级为无声，不影响游戏
            self.available = False

    # ------------------------------------------------------------------
    # 波形合成原语
    # ------------------------------------------------------------------
    def _tone(self, freq, duration, wave='sine', decay=8.0, volume=1.0, attack=0.005):
        """合成单音，带指数衰减包络"""
        n = max(1, int(self.SAMPLE_RATE * duration))
        t = np.linspace(0, duration, n, endpoint=False)

        if wave == 'sine':
            data = np.sin(2 * np.pi * freq * t)
        elif wave == 'square':
            data = np.sign(np.sin(2 * np.pi * freq * t))
        elif wave == 'triangle':
            data = 2.0 * np.abs(2.0 * (t * freq - np.floor(t * freq + 0.5))) - 1.0
        elif wave == 'saw':
            data = 2.0 * (t * freq - np.floor(t * freq + 0.5))
        elif wave == 'noise':
            data = np.random.uniform(-1.0, 1.0, n)
        else:
            data = np.sin(2 * np.pi * freq * t)

        # 指数衰减包络
        envelope = np.exp(-decay * t)
        # 短促 attack，消除起始爆音
        a_n = max(1, int(self.SAMPLE_RATE * attack))
        if a_n < n:
            envelope[:a_n] *= np.linspace(0.0, 1.0, a_n)

        data = data * envelope * volume * 0.4
        return np.clip(data * 32767, -32768, 32767).astype(np.int16)

    def _sweep(self, f_start, f_end, duration, decay=6.0, volume=1.0, wave='sine'):
        """合成频率扫动音（上滑/下滑）"""
        n = max(1, int(self.SAMPLE_RATE * duration))
        t = np.linspace(0, duration, n, endpoint=False)
        freq = np.linspace(f_start, f_end, n)
        phase = 2 * np.pi * np.cumsum(freq) / self.SAMPLE_RATE
        if wave == 'sine':
            data = np.sin(phase)
        elif wave == 'square':
            data = np.sign(np.sin(phase))
        else:
            data = np.sin(phase)
        envelope = np.exp(-decay * t)
        data = data * envelope * volume * 0.4
        return np.clip(data * 32767, -32768, 32767).astype(np.int16)

    def _concat(self, chunks, gap=0.0):
        """顺序拼接多段波形"""
        gap_n = int(self.SAMPLE_RATE * gap)
        total = sum(len(c) for c in chunks) + gap_n * max(0, len(chunks) - 1)
        out = np.zeros(max(1, total), dtype=np.int16)
        pos = 0
        for c in chunks:
            end = min(pos + len(c), len(out))
            mixed = out[pos:end].astype(np.float32) + c[:end - pos].astype(np.float32)
            out[pos:end] = np.clip(mixed, -32768, 32767).astype(np.int16)
            pos = end + gap_n
        return out

    def _arp(self, freqs, step, duration, decay=6.0, volume=1.0, wave='sine'):
        """合成琶音：各音按 step 间隔依次进入并自然叠加"""
        chunks = [self._tone(f, duration, wave=wave, decay=decay, volume=volume) for f in freqs]
        offset = max(1, int(self.SAMPLE_RATE * step))
        total = offset * (len(chunks) - 1) + len(chunks[0])
        out = np.zeros(total, dtype=np.float32)
        for i, c in enumerate(chunks):
            s = i * offset
            out[s:s + len(c)] += c.astype(np.float32)
        return np.clip(out, -32768, 32767).astype(np.int16)

    def _chord(self, freqs, duration, decay=3.0, volume=1.0):
        """合成和弦：所有音同时发声"""
        return self._arp(freqs, 0.0, duration, decay=decay, volume=volume)

    def _noise_burst(self, duration, decay=10.0, volume=1.0, lowpass=0.35):
        """合成噪声爆破（爆炸/撞击）"""
        n = max(1, int(self.SAMPLE_RATE * duration))
        data = np.random.uniform(-1.0, 1.0, n)
        # 简易一阶低通，让爆炸声更「厚重」而非刺耳
        if 0 < lowpass < 1:
            b = np.zeros(n, dtype=np.float64)
            acc = 0.0
            for i in range(n):
                acc += lowpass * (data[i] - acc)
                b[i] = acc
            data = b
            data = data / (np.max(np.abs(data)) + 1e-9)
        t = np.linspace(0, duration, n, endpoint=False)
        data = data * np.exp(-decay * t) * volume * 0.5
        return np.clip(data * 32767, -32768, 32767).astype(np.int16)

    def _register(self, name, data):
        """注册为 pygame.Sound

        自适应 mixer 实际声道数：本项目内部统一合成单声道波形，
        但 constants.py 在导入时已调用 pygame.init()，可能把 mixer
        初始化为立体声。此处根据 get_init() 返回的 channels 把单声道
        数组扩展/压缩为匹配形状，避免 make_sound 抛 ValueError。
        """
        try:
            init = pygame.mixer.get_init()
            if not init:
                return
            channels = init[2]
            arr = np.asarray(data, dtype=np.int16)
            if arr.ndim == 1 and channels == 2:
                # 单声道 -> 立体声：左右声道复制
                arr = np.column_stack((arr, arr))
            elif arr.ndim == 2 and channels == 1:
                # 立体声 -> 单声道：取均值
                arr = arr.mean(axis=1).astype(np.int16)
            self._sounds[name] = pygame.sndarray.make_sound(np.ascontiguousarray(arr))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 音色表
    # ------------------------------------------------------------------
    def _build_all(self):
        """预生成全部固定音色"""
        S = self._register

        # 球撞墙：低频正弦 + 少量噪声
        S('wall', self._concat([
            self._tone(120, 0.08, 'sine', decay=22.0, volume=0.9),
            self._noise_burst(0.03, decay=40.0, volume=0.25),
        ]))

        # 撞障碍物：方波，比撞墙更「硬」
        S('obstacle', self._concat([
            self._tone(200, 0.09, 'square', decay=18.0, volume=0.55),
            self._noise_burst(0.05, decay=30.0, volume=0.3),
        ]))

        # 拾取道具：三音上升琶音 C5-E5-G5
        S('powerup', self._arp([523.25, 659.25, 783.99], 0.055, 0.16, decay=7.0, volume=0.9))

        # 炸弹爆炸：噪声爆破 + 低频下沉
        S('explode', self._concat([
            self._noise_burst(0.30, decay=9.0, volume=1.0, lowpass=0.25),
            self._sweep(160, 45, 0.35, decay=7.0, volume=0.8),
        ]))

        # 超级炸弹：更强的爆炸
        S('explode_big', self._concat([
            self._noise_burst(0.45, decay=6.0, volume=1.0, lowpass=0.18),
            self._sweep(220, 35, 0.50, decay=5.0, volume=0.9),
            self._chord([110, 164.81], 0.30, decay=6.0, volume=0.5),
        ]))

        # 连击升档：纯四度双音上行
        S('combo_up', self._arp([523.25, 784.00], 0.045, 0.14, decay=9.0, volume=0.85))

        # 成就解锁：四音上行大调琶音
        S('achievement', self._arp([523.25, 659.25, 783.99, 1046.50], 0.075, 0.30, decay=4.0, volume=0.9))

        # 通关：C 大三和弦 + 高八度延音
        S('levelup', self._concat([
            self._chord([523.25, 659.25, 783.99], 0.55, decay=3.0, volume=0.85),
            self._tone(1046.50, 0.45, 'sine', decay=4.0, volume=0.7),
        ]))

        # 失败：下行小三度 + 轻微失真
        fail = self._concat([
            self._tone(392.00, 0.22, 'triangle', decay=6.0, volume=0.8),
            self._tone(311.13, 0.45, 'triangle', decay=4.0, volume=0.8),
        ])
        S('gameover', fail)

        # 获得金币：高频双音 E6-B6
        S('coin', self._arp([1318.51, 1975.53], 0.05, 0.13, decay=10.0, volume=0.7))

        # 操作无效 / 金币不足：低频短促方波
        S('deny', self._tone(150, 0.10, 'square', decay=16.0, volume=0.5))

        # 放置球：中频正弦，短 attack
        S('place', self._tone(440, 0.07, 'sine', decay=18.0, volume=0.75))

        # 删除球（低分惩罚）：下滑音
        S('ball_lost', self._sweep(400, 120, 0.25, decay=8.0, volume=0.8))

        # UI 选择移动：极短高频点击
        S('ui_move', self._tone(880, 0.035, 'sine', decay=30.0, volume=0.45))
        # UI 确认
        S('ui_select', self._arp([659.25, 987.77], 0.04, 0.10, decay=14.0, volume=0.6))
        # UI 返回
        S('ui_back', self._arp([659.25, 440.00], 0.04, 0.10, decay=14.0, volume=0.6))

        # Boss 相关
        S('boss_hit', self._concat([
            self._tone(180, 0.10, 'square', decay=16.0, volume=0.6),
            self._noise_burst(0.08, decay=25.0, volume=0.4),
        ]))
        S('boss_spawn', self._concat([
            self._sweep(80, 240, 0.70, decay=2.5, volume=0.9),
            self._chord([120, 180, 240], 0.50, decay=3.5, volume=0.6),
        ]))
        S('boss_dead', self._concat([
            self._noise_burst(0.50, decay=5.0, volume=1.0, lowpass=0.2),
            self._sweep(300, 50, 0.60, decay=4.0, volume=0.9),
            self._arp([523.25, 659.25, 783.99, 1046.50], 0.06, 0.25, decay=5.0, volume=0.8),
        ]))

        # 机关相关
        S('portal', self._sweep(600, 1400, 0.18, decay=9.0, volume=0.55))
        S('boost', self._sweep(400, 1200, 0.15, decay=10.0, volume=0.6))
        S('brick_crack', self._concat([
            self._noise_burst(0.06, decay=30.0, volume=0.5, lowpass=0.5),
            self._tone(300, 0.05, 'square', decay=25.0, volume=0.4),
        ]))
        S('brick_break', self._concat([
            self._noise_burst(0.22, decay=12.0, volume=0.9, lowpass=0.4),
            self._sweep(700, 200, 0.20, decay=10.0, volume=0.6),
        ]))
        S('ring_score', self._arp([1046.50, 1318.51], 0.045, 0.14, decay=10.0, volume=0.65))
        S('spike', self._tone(90, 0.14, 'saw', decay=14.0, volume=0.6))

        # 限时模式 FEVER TIME
        S('fever', self._concat([
            self._arp([523.25, 659.25, 783.99, 1046.50, 1318.51], 0.05, 0.20, decay=5.0, volume=0.85),
            self._chord([1046.50, 1318.51, 1567.98], 0.40, decay=4.0, volume=0.7),
        ]))

        # 新纪录
        S('record', self._concat([
            self._arp([783.99, 987.77, 1174.66, 1567.98], 0.07, 0.28, decay=4.0, volume=0.9),
            self._chord([1567.98, 1975.53], 0.45, decay=3.0, volume=0.7),
        ]))

        # 低分危险心跳
        S('heartbeat', self._concat([
            self._tone(58, 0.13, 'sine', decay=16.0, volume=1.0),
            self._tone(52, 0.16, 'sine', decay=13.0, volume=0.8),
        ], gap=0.10))

        # 里程碑（进度条 50% / 80%）
        S('milestone', self._arp([659.25, 880.00], 0.06, 0.20, decay=6.0, volume=0.75))

    # ------------------------------------------------------------------
    # 播放接口
    # ------------------------------------------------------------------
    def combo_freq(self, combo):
        """按连击数计算音高：五声音阶 × 三档八度，16+ 封顶 A6

        连击 1-5   : C4 D4 E4 G4 A4
        连击 6-10  : C5 D5 E5 G5 A5
        连击 11-15 : C6 D6 E6 G6 A6
        连击 16+   : 恒为 A6（封顶），改由 _ensure_combo_sound 叠加和声层

        必须保证音高随连击单调不降：此前用 min(octave,2) 封顶八度但
        音阶索引仍回绕，导致 16 连击（1046Hz）比 15 连击（1760Hz）更低。
        """
        combo = max(1, int(combo))
        if combo > 15:
            return self.COMBO_PITCH_CAP_HZ
        octave = (combo - 1) // 5
        idx = (combo - 1) % 5
        return self.PENTATONIC[idx] * (2 ** octave)

    def _ensure_combo_sound(self, combo):
        """懒加载连击音高（封顶后共用音色，避免无限生成）

        连击 16+ 叠加纯五度和声，在音高不再上升的情况下继续表达强度提升。
        """
        combo = max(1, int(combo))
        freq = self.combo_freq(combo)
        layered = combo > 15
        name = f'hit_{freq:.2f}{"_h" if layered else ""}'
        if name not in self._sounds:
            if layered:
                data = self._chord([freq, freq * 1.5], 0.12, decay=10.0, volume=0.85)
            else:
                data = self._tone(freq, 0.12, 'sine', decay=11.0, volume=0.9)
            self._register(name, data)
        return name

    def play(self, name, combo=None):
        """播放音效

        Args:
            name: 音色 ID
            combo: 不为 None 时按连击数动态生成音高（覆盖 name）
        """
        if not self.enabled or not self.available or self.volume <= 0:
            return
        try:
            if combo is not None:
                name = self._ensure_combo_sound(combo)

            snd = self._sounds.get(name)
            if snd is None:
                return

            now = pygame.time.get_ticks()
            # 25ms 内同名音效去重，防止 20+ 球密集碰撞时爆音
            if now - self._last_play.get(name, -9999) < self.DEDUP_MS:
                return
            self._last_play[name] = now

            snd.set_volume(self.volume)
            snd.play()
        except Exception:
            # 音频播放异常绝不应中断游戏循环
            pass

    def stop_all(self):
        """停止所有正在播放的音效"""
        if not self.available:
            return
        try:
            pygame.mixer.stop()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 设置
    # ------------------------------------------------------------------
    def set_volume(self, volume):
        self.volume = max(0.0, min(1.0, float(volume)))

    def toggle(self):
        """切换静音，返回切换后的开关状态"""
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_all()
        return self.enabled

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.stop_all()

    def preload_combo_range(self, max_combo=25):
        """启动时预生成常用连击音高，避免首次触发时的合成延迟"""
        if not self.available:
            return
        for c in range(1, max_combo + 1):
            self._ensure_combo_sound(c)


# 全局音频实例（由 launcher 初始化后注入）
_audio_instance = None


def get_audio():
    """获取全局音频实例（未初始化时返回静默占位对象）"""
    global _audio_instance
    if _audio_instance is None:
        _audio_instance = _NullAudio()
    return _audio_instance


def init_audio(enabled=True, volume=0.6):
    """初始化全局音频实例"""
    global _audio_instance
    _audio_instance = AudioSystem(enabled=enabled, volume=volume)
    return _audio_instance


class _NullAudio:
    """静默占位对象：接口与 AudioSystem 一致，但不发声"""
    available = False
    enabled = False
    volume = 0.0

    def play(self, *args, **kwargs):
        pass

    def stop_all(self):
        pass

    def set_volume(self, v):
        self.volume = max(0.0, min(1.0, float(v)))

    def toggle(self):
        self.enabled = not self.enabled
        return self.enabled

    def set_enabled(self, e):
        self.enabled = bool(e)

    def combo_freq(self, combo):
        return 440.0

    def preload_combo_range(self, *a, **k):
        pass
