"""
弹球游戏 v5.0 - 粒子与特效模块

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- P02 修复：FloatingText 每帧创建 2 个中文字体 → 改用 FontManager 缓存
- P06 修复：Particle 每帧新建临时 Surface → 按 (颜色,尺寸) 缓存
- T2.4 新增：冲击波环 Shockwave、碰撞闪光 CollisionFlash、电弧 LightningArc
- T2.9 新增：危险渐晕 DangerVignette（低分警告）
- 所有特效支持密度缩放，配合设置菜单的粒子密度档位
"""

import pygame
import random
import math
from constants import *

# 全局粒子密度缩放（由设置菜单写入，1.0 = 高）
DENSITY_SCALE = 1.0


def set_density_scale(scale):
    """设置全局粒子密度缩放（low=0.4 / medium=0.7 / high=1.0）"""
    global DENSITY_SCALE
    DENSITY_SCALE = max(0.1, min(1.0, float(scale)))


def scaled_count(n):
    """按当前密度档位缩放粒子数量"""
    return max(1, int(n * DENSITY_SCALE))


class Particle:
    """粒子特效类

    性能优化（P06）：Surface 按 (颜色, 尺寸) 全局缓存，
    透明度通过 set_alpha 施加在缓存副本上，避免每帧新建。
    """

    # {(color_tuple, size): Surface}
    _surface_cache = {}
    _CACHE_LIMIT = 300

    def __init__(self, x, y, color, velocity=None, lifetime=30, size=3, gravity=0.1):
        self.x = x
        self.y = y
        self.color = color
        self.size = max(1, int(size))
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)
        self.gravity = gravity

        # 如果没有指定速度，随机生成
        if velocity is None:
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1, 4)
            self.dx = speed * math.cos(angle)
            self.dy = speed * math.sin(angle)
        else:
            self.dx, self.dy = velocity

        self.alpha = 255

    @classmethod
    def _get_surface(cls, color, size):
        """获取缓存的粒子 Surface"""
        key = (color, size)
        surf = cls._surface_cache.get(key)
        if surf is None:
            dim = size * 2 + 2
            surf = pygame.Surface((dim, dim), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*color, 255), (dim // 2, dim // 2), size)
            if len(cls._surface_cache) >= cls._CACHE_LIMIT:
                cls._surface_cache.clear()
            cls._surface_cache[key] = surf
        return surf

    def update(self):
        """更新粒子状态"""
        self.x += self.dx
        self.y += self.dy
        self.lifetime -= 1

        # 计算透明度
        self.alpha = int(255 * (self.lifetime / self.max_lifetime))

        # 重力效果
        self.dy += self.gravity

        return self.lifetime > 0

    def draw(self, screen):
        """绘制粒子（使用缓存 Surface + set_alpha）"""
        if self.alpha <= 0:
            return
        base = Particle._get_surface(self.color, self.size)
        surf = base.copy()
        surf.set_alpha(self.alpha)
        half = surf.get_width() // 2
        screen.blit(surf, (int(self.x - half), int(self.y - half)))

    @classmethod
    def clear_cache(cls):
        cls._surface_cache.clear()


class FloatingText:
    """浮动文字类（用于显示得分）

    性能优化（P02）：原实现每帧创建 2 个中文字体对象（普通 + 缩放），
    场上 200 个粒子时每帧构造 400 次，是卡顿主因。
    现改用 FontManager 缓存，并移除多余的第二次渲染。
    """

    def __init__(self, x, y, text, color=GOLD, size=24, lifetime=40, dy=-2.0):
        self.x = x
        self.y = y
        self.text = str(text)
        self.color = color
        self.size = size
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)
        self.dy = dy
        # 缓存渲染结果，避免每帧重复 render
        self._cached = None
        self._cached_scale = None

    def update(self):
        """更新浮动文字"""
        self.y += self.dy
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, screen):
        """绘制浮动文字"""
        if self.lifetime <= 0:
            return
        from ui.font_manager import FontManager

        alpha = int(255 * (self.lifetime / self.max_lifetime))
        # 缩放效果：出现时放大后回落
        progress = 1 - self.lifetime / self.max_lifetime
        scale = 1.0 + (1 - min(1.0, progress * 2.5)) * 0.5

        # 量化缩放档位，让缓存真正命中（每 0.1 一档）
        scale_key = round(scale, 1)
        if self._cached is None or self._cached_scale != scale_key:
            font_size = max(10, int(self.size * scale_key))
            surf = FontManager.render_mixed(self.text, font_size, self.color)
            self._cached = surf
            self._cached_scale = scale_key

        surf = self._cached
        if alpha < 255:
            surf = surf.copy()
            surf.set_alpha(alpha)
        screen.blit(surf, surf.get_rect(center=(int(self.x), int(self.y))))


class Shockwave:
    """冲击波环（T2.4）

    从碰撞点扩散的圆环，半径 0→max_radius，alpha 由强到 0。
    强度分级：普通碰撞细环；连击≥8 双层环；爆炸三层环。
    """

    def __init__(self, x, y, color=WHITE, max_radius=60, lifetime=18, width=3, rings=1):
        self.x = x
        self.y = y
        self.color = color
        self.max_radius = max_radius
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)
        self.width = width
        self.rings = max(1, rings)
        # 多层环的相位偏移
        self._offsets = [i * 0.18 for i in range(self.rings)]

    def update(self):
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, screen):
        if self.lifetime <= 0:
            return
        progress = 1 - self.lifetime / self.max_lifetime
        alpha = int(200 * (1 - progress))
        if alpha <= 0:
            return

        for offset in self._offsets:
            p = max(0.0, min(1.0, progress - offset))
            if p <= 0:
                continue
            radius = max(1, int(self.max_radius * p))
            ring_alpha = int(alpha * (1 - offset * 0.5))
            if ring_alpha <= 0:
                continue
            size = radius * 2 + self.width * 2 + 2
            surf = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*self.color, ring_alpha),
                               (size // 2, size // 2), radius, self.width)
            screen.blit(surf, (int(self.x - size // 2), int(self.y - size // 2)))


class CollisionFlash:
    """碰撞闪光（T2.4）

    碰撞点绘制 2 帧白色高亮圆，制造「击中」的瞬时反馈。
    """

    def __init__(self, x, y, radius=20, lifetime=3):
        self.x = x
        self.y = y
        self.radius = radius
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)

    def update(self):
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, screen):
        if self.lifetime <= 0:
            return
        ratio = self.lifetime / self.max_lifetime
        alpha = int(180 * ratio)
        r = max(1, int(self.radius * (2 - ratio)))
        size = r * 2 + 2
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(surf, (255, 255, 255, alpha), (size // 2, size // 2), r)
        screen.blit(surf, (int(self.x - size // 2), int(self.y - size // 2)))


class LightningArc:
    """闪电球链式跳电的电弧（T3.1）

    用折线模拟电弧，寿命极短（6 帧），视觉上呈锯齿状。
    """

    def __init__(self, points, color=ELECTRIC, lifetime=6, width=2):
        self.points = list(points)
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)
        self.width = width

    def update(self):
        self.lifetime -= 1
        return self.lifetime > 0

    def draw(self, screen):
        if self.lifetime <= 0 or len(self.points) < 2:
            return
        alpha = int(255 * (self.lifetime / self.max_lifetime))
        # 生成锯齿路径
        jagged = []
        for i in range(len(self.points) - 1):
            x1, y1 = self.points[i]
            x2, y2 = self.points[i + 1]
            jagged.append((x1, y1))
            segs = 4
            for s in range(1, segs):
                t = s / segs
                mx = x1 + (x2 - x1) * t + random.uniform(-8, 8)
                my = y1 + (y2 - y1) * t + random.uniform(-8, 8)
                jagged.append((mx, my))
        jagged.append(self.points[-1])

        arc_surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        try:
            pygame.draw.lines(arc_surf, (*self.color, alpha), False,
                              [(int(a), int(b)) for a, b in jagged], self.width)
            # 外层辉光
            pygame.draw.lines(arc_surf, (255, 255, 255, alpha // 2), False,
                              [(int(a), int(b)) for a, b in jagged], max(1, self.width - 1))
        except Exception:
            return
        screen.blit(arc_surf, (0, 0))


class DangerVignette:
    """低分危险渐晕（T2.9）

    score < DANGER_SCORE_THRESHOLD 时屏幕四周红色渐晕，按频率脉动。
    score < DANGER_CRITICAL_SCORE 时脉动加速。
    渐晕 Surface 预渲染并缓存，仅按脉动调整 alpha（性能优化）。
    """

    _cached_surface = None

    def __init__(self):
        self.intensity = 0.0     # 0~1，平滑过渡

    @classmethod
    def _build_surface(cls):
        """预渲染红色渐晕（仅一次）"""
        surf = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        # 四边向内渐变，用多条半透明矩形叠加模拟
        steps = 24
        for i in range(steps):
            t = i / steps
            alpha = int(150 * (1 - t) ** 2)
            thickness = int(90 * (1 - t))
            if thickness <= 0:
                continue
            color = (255, 40, 40, alpha)
            pygame.draw.rect(surf, color, (0, 0, WINDOW_WIDTH, thickness))
            pygame.draw.rect(surf, color, (0, WINDOW_HEIGHT - thickness, WINDOW_WIDTH, thickness))
            pygame.draw.rect(surf, color, (0, 0, thickness, WINDOW_HEIGHT))
            pygame.draw.rect(surf, color, (WINDOW_WIDTH - thickness, 0, thickness, WINDOW_HEIGHT))
        cls._cached_surface = surf
        return surf

    def update(self, score, dt_ms):
        """根据分数更新渐晕强度（平滑插值，避免突变）"""
        target = 0.0
        if score < DANGER_CRITICAL_SCORE:
            target = 1.0
        elif score < DANGER_SCORE_THRESHOLD:
            target = 0.55
        # 平滑趋近目标
        rate = min(1.0, dt_ms / 250.0)
        self.intensity += (target - self.intensity) * rate
        if self.intensity < 0.01:
            self.intensity = 0.0
        return self.intensity > 0

    def draw(self, screen):
        if self.intensity <= 0:
            return
        surf = DangerVignette._cached_surface or DangerVignette._build_surface()
        # 脉动：危险时 1Hz，临界时 2Hz
        hz = DANGER_CRITICAL_PULSE_HZ if self.intensity > 0.8 else DANGER_PULSE_HZ
        t = pygame.time.get_ticks() / 1000.0
        pulse = 0.55 + 0.45 * math.sin(2 * math.pi * hz * t)
        alpha = int(255 * self.intensity * pulse)
        if alpha <= 0:
            return
        out = surf.copy()
        out.set_alpha(alpha)
        screen.blit(out, (0, 0))

    @classmethod
    def clear_cache(cls):
        cls._cached_surface = None


class ComboBanner:
    """连击横幅（T2.5）：达到 MAX COMBO 时全屏闪现"""

    def __init__(self, text="MAX COMBO!", color=GOLD, lifetime=60):
        self.text = text
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(1, lifetime)
        self.scale = 0.3

    def update(self):
        self.lifetime -= 1
        # 弹出动画：快速放大后回落
        progress = 1 - self.lifetime / self.max_lifetime
        if progress < 0.25:
            self.scale = 0.3 + (progress / 0.25) * 0.9      # 放大到 1.2
        else:
            self.scale = 1.2 - min(1.0, (progress - 0.25) / 0.3) * 0.2   # 回落到 1.0
        return self.lifetime > 0

    def draw(self, screen):
        if self.lifetime <= 0:
            return
        from ui.font_manager import FontManager
        alpha = int(255 * min(1.0, self.lifetime / (self.max_lifetime * 0.4)))
        size = max(20, int(56 * self.scale))
        surf = FontManager.render_mixed(self.text, size, self.color, bold=True)
        if alpha < 255:
            surf = surf.copy()
            surf.set_alpha(alpha)
        y = int(WINDOW_HEIGHT * 0.32)
        screen.blit(surf, surf.get_rect(center=(WINDOW_WIDTH // 2, y)))


class AchievementBanner:
    """成就解锁横幅（T2.6）

    从屏幕上方滑入 → 停留 2.5 秒 → 滑出。
    多个成就排队依次播放，间隔 0.8 秒（由 AchievementBannerQueue 管理）。
    """

    SLIDE_FRAMES = 18

    def __init__(self, title, subtitle, reward=0):
        self.title = title
        self.subtitle = subtitle
        self.reward = reward
        hold_frames = int(ACHIEVEMENT_BANNER_HOLD_MS / (1000 / FPS))
        self.lifetime = self.SLIDE_FRAMES * 2 + hold_frames
        self.max_lifetime = self.lifetime
        self.height = 74

    def update(self):
        self.lifetime -= 1
        return self.lifetime > 0

    def _y_offset(self):
        """计算当前纵向偏移（滑入/滑出）"""
        elapsed = self.max_lifetime - self.lifetime
        if elapsed < self.SLIDE_FRAMES:
            # 滑入：从 -height 到 0
            t = elapsed / self.SLIDE_FRAMES
            t = 1 - (1 - t) ** 3       # ease-out
            return int(-self.height + self.height * t)
        if self.lifetime < self.SLIDE_FRAMES:
            # 滑出：从 0 到 -height
            t = 1 - self.lifetime / self.SLIDE_FRAMES
            t = t ** 2                 # ease-in
            return int(-self.height * t)
        return 0

    def draw(self, screen):
        if self.lifetime <= 0:
            return
        from ui.font_manager import FontManager

        y = 10 + self._y_offset()
        w = min(WINDOW_WIDTH - 80, 460)
        x = (WINDOW_WIDTH - w) // 2

        panel = pygame.Surface((w, self.height), pygame.SRCALPHA)
        # 深色半透明底
        pygame.draw.rect(panel, (18, 20, 30, 225), (0, 0, w, self.height),
                         border_radius=10)
        # 金色边框
        pygame.draw.rect(panel, (255, 215, 0, 235), (0, 0, w, self.height),
                         width=2, border_radius=10)
        # 左侧奖杯图标块
        pygame.draw.rect(panel, (255, 215, 0, 40), (6, 6, 46, self.height - 12),
                         border_radius=8)
        screen.blit(panel, (x, y))

        icon_font = FontManager.get_emoji(26) if FontManager.has_emoji_font() else FontManager.get(26)
        try:
            icon = icon_font.render('🏆', True, GOLD)
            screen.blit(icon, icon.get_rect(center=(x + 29, y + self.height // 2)))
        except Exception:
            pass

        title_surf = FontManager.render_mixed(
            f"成就解锁：{self.title}", 20, GOLD, bold=True)
        screen.blit(title_surf, (x + 60, y + 12))

        sub_text = self.subtitle
        if self.reward:
            sub_text = f"{self.subtitle}    奖励 +{self.reward} 积分"
        sub_surf = FontManager.render_mixed(sub_text, 15, UI_TEXT_DIM)
        screen.blit(sub_surf, (x + 60, y + 42))


class AchievementBannerQueue:
    """成就横幅队列：多个成就同时解锁时依次播放，不重叠"""

    def __init__(self):
        self.queue = []
        self.current = None
        self.gap_frames = int(ACHIEVEMENT_BANNER_QUEUE_GAP_MS / (1000 / FPS))
        self._gap = 0

    def push(self, title, subtitle, reward=0):
        self.queue.append(AchievementBanner(title, subtitle, reward))

    def update(self):
        if self.current is not None:
            if not self.current.update():
                self.current = None
                self._gap = self.gap_frames
            return
        if self._gap > 0:
            self._gap -= 1
            return
        if self.queue:
            self.current = self.queue.pop(0)

    def draw(self, screen):
        if self.current is not None:
            self.current.draw(screen)

    def __bool__(self):
        return bool(self.current or self.queue)


def spawn_particles(target, x, y, color, count=10, size=3, speed=None, lifetime=30):
    """便捷函数：批量生成粒子（自动按密度档位缩放）"""
    n = scaled_count(count)
    out = []
    for _ in range(n):
        if speed is not None:
            angle = random.uniform(0, 2 * math.pi)
            sp = random.uniform(speed * 0.4, speed)
            vel = (sp * math.cos(angle), sp * math.sin(angle))
            out.append(Particle(x, y, color, velocity=vel, size=size, lifetime=lifetime))
        else:
            out.append(Particle(x, y, color, size=size, lifetime=lifetime))
    return out


def spawn_explosion(target, x, y, color=RED, count=30, size=5):
    """爆炸特效：高速向外扩散的粒子"""
    return spawn_particles(target, x, y, color, count=count, size=size,
                           speed=9.0, lifetime=34)
