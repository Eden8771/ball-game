"""
弹球游戏 v5.0 - Ball类模块

定义各种类型的球及其行为。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- T1.2 球种得分表重平衡（补偿连击倍率修复带来的收益下降）
- T1.7 速度封顶 / 最低速度保护（修复 B09 磁铁球无限加速）
- T1.7 墙壁碰撞计分冷却（修复 B08 卡墙角刷分）
- T1.7 炸弹球索引错位改由 main 侧用对象引用处理（B14）
- T2.3 球体拖尾
- T0.1 字体改用 FontManager（修复 P01 每帧重建字体）
- T3.1 新增 4 种球：分裂球 / 冰冻球 / 闪电球 / 幽灵球
"""

import pygame
import random
import math
from collections import deque
from constants import *


class Ball:
    """球类"""

    # 球类型定义（v5.0 平衡调整）
    # unlock_level: 从该关卡起才会随机出现，保证前期简单、后期有变化
    BALL_TYPES = {
        'normal': {
            'name': '普通球',
            'color_range': [RED, BLUE, GREEN, YELLOW, ORANGE, PURPLE],
            'radius_range': (15, 30),
            'speed_range': (3, 6),
            'wall_score': 10,       # v4.0.5: 8
            'collision_score': 30,  # v4.0.5: 20
            'probability': 0.50,
            'unlock_level': 1,
            'label': '',
        },
        'heavy': {
            'name': '重球',
            'color': DARK_GRAY,
            'radius_range': (25, 35),
            'speed_range': (2, 4),
            'wall_score': 22,       # v4.0.5: 18
            'collision_score': 42,  # v4.0.5: 30
            'probability': 0.12,
            'unlock_level': 1,
            'label': 'H',
        },
        'light': {
            'name': '轻球',
            'color': LIGHT_BLUE,
            'radius_range': (12, 20),
            'speed_range': (5, 8),
            'wall_score': 6,        # v4.0.5: 4
            'collision_score': 20,  # v4.0.5: 15
            'probability': 0.13,
            'unlock_level': 1,
            'label': 'L',
        },
        'bomb': {
            'name': '炸弹球',
            'color': RED,
            'radius_range': (20, 28),
            'speed_range': (3, 5),
            'wall_score': 15,       # v4.0.5: 12
            'collision_score': 45,  # v4.0.5: 35
            'probability': 0.06,
            'unlock_level': 1,
            'special': 'explode',
            'label': 'B',
        },
        'magnet': {
            'name': '磁铁球',
            'color': PURPLE,
            'radius_range': (18, 25),
            'speed_range': (3, 5),
            'wall_score': 12,       # v4.0.5: 10
            'collision_score': 35,  # v4.0.5: 25
            'probability': 0.04,
            'unlock_level': 2,
            'special': 'magnet',
            'label': 'M',
        },
        'rainbow': {
            'name': '彩虹球',
            'colors': [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE],
            'radius_range': (18, 28),
            'speed_range': (4, 6),
            'wall_score': 18,       # v4.0.5: 15
            'collision_score': 55,  # v4.0.5: 45
            'probability': 0.02,
            'unlock_level': 3,
            'special': 'rainbow',
            'label': 'R',
        },
        # ---------- v5.0 新增球种（T3.1）----------
        'split': {
            'name': '分裂球',
            'color': NEON_GREEN,
            'radius_range': (18, 26),
            'speed_range': (3, 5),
            'wall_score': 8,
            'collision_score': 28,
            'probability': 0.05,
            'unlock_level': 3,
            'special': 'split',
            'label': 'S',
        },
        'ice': {
            'name': '冰冻球',
            'color': ICE_BLUE,
            'radius_range': (18, 26),
            'speed_range': (3, 5),
            'wall_score': 12,
            'collision_score': 32,
            'probability': 0.03,
            'unlock_level': 4,
            'special': 'ice',
            'label': 'F',
        },
        'lightning': {
            'name': '闪电球',
            'color': ELECTRIC,
            'radius_range': (16, 24),
            'speed_range': (5, 7),
            'wall_score': 14,
            'collision_score': 38,
            'probability': 0.03,
            'unlock_level': 5,
            'special': 'lightning',
            'label': 'E',
        },
        'ghost': {
            'name': '幽灵球',
            'color': GHOST_WHITE,
            'radius_range': (16, 24),
            'speed_range': (4, 6),
            'wall_score': 20,
            'collision_score': 50,
            'probability': 0.02,
            'unlock_level': 6,
            'special': 'ghost',
            'label': 'G',
        },
    }

    # 拖尾 Surface 缓存：{(color, radius): Surface}，避免每帧新建（性能）
    _trail_cache = {}

    def __init__(self, x, y, ball_type=None, level=1, generation=0):
        self.x = x
        self.y = y

        # 如果没有指定类型，根据概率随机选择
        if ball_type is None:
            ball_type = self._select_ball_type(level)

        self.ball_type = ball_type
        type_info = self.BALL_TYPES.get(ball_type) or self.BALL_TYPES['normal']

        # 设置半径
        radius_min, radius_max = type_info['radius_range']
        self.radius = random.randint(radius_min, radius_max)

        # 设置速度
        speed_min, speed_max = type_info['speed_range']
        self.speed = random.uniform(speed_min, speed_max)

        # 随机选择一个方向作为初始运动方向
        angle = random.uniform(0, 2 * math.pi)
        self.dx = self.speed * math.cos(angle)
        self.dy = self.speed * math.sin(angle)

        # 设置颜色
        if 'color' in type_info:
            self.color = type_info['color']
        elif 'colors' in type_info:
            self.colors = type_info['colors']
            self.color_index = 0
            self.color = self.colors[0]
            self.color_change_timer = 0
        else:
            self.color = random.choice(type_info['color_range'])

        # 特殊属性
        self.special = type_info.get('special', None)
        self.blink_timer = 0          # 用于炸弹球闪烁
        self.label = type_info.get('label', '')

        # ---------- v5.0 新增状态 ----------
        self.generation = generation          # 分裂球代数，>= SPLIT_GENERATION_LIMIT 不再分裂
        self.speed_scale = 1.0                # 速度爆发道具的倍率，结束时精确还原
        self.slow_factor = 1.0                # 冰冻球造成的减速，move() 中非破坏性施加
        self.slow_until = 0                   # 减速过期时刻
        self.bonus_multiplier = 1.0           # 被减速球的额外得分倍率（风险换收益）
        self.last_wall_hit = -99999           # 墙壁碰撞计分冷却（修复 B08）
        self.trail = deque(maxlen=TRAIL_LENGTH)
        self.charge_timer = 0                 # 闪电球跳电节流
        self.spawn_tick = pygame.time.get_ticks()

    # ------------------------------------------------------------------
    # 类型选择
    # ------------------------------------------------------------------
    def _select_ball_type(self, level=1):
        """根据概率选择球类型（按关卡解锁进度过滤）"""
        candidates = [(bt, info) for bt, info in self.BALL_TYPES.items()
                      if level >= info.get('unlock_level', 1)]
        if not candidates:
            return 'normal'

        names = [bt for bt, _ in candidates]
        weights = [info['probability'] for _, info in candidates]
        try:
            return random.choices(names, weights=weights, k=1)[0]
        except Exception:
            return 'normal'

    @classmethod
    def available_types(cls, level=1):
        """返回指定关卡已解锁的球种列表（供 UI 展示）"""
        return [bt for bt, info in cls.BALL_TYPES.items()
                if level >= info.get('unlock_level', 1)]

    # ------------------------------------------------------------------
    # 速度控制（修复 B09：磁铁球无限加速）
    # ------------------------------------------------------------------
    def clamp_speed(self):
        """把速度限制在 [MIN_BALL_SPEED, MAX_BALL_SPEED] 区间"""
        speed = math.hypot(self.dx, self.dy)
        if speed <= 0.0001:
            # 速度归零时给一个随机方向，避免球静止卡死
            angle = random.uniform(0, 2 * math.pi)
            self.dx = MIN_BALL_SPEED * math.cos(angle)
            self.dy = MIN_BALL_SPEED * math.sin(angle)
            return
        if speed > MAX_BALL_SPEED:
            scale = MAX_BALL_SPEED / speed
            self.dx *= scale
            self.dy *= scale
        elif speed < MIN_BALL_SPEED:
            scale = MIN_BALL_SPEED / speed
            self.dx *= scale
            self.dy *= scale

    def apply_speed_scale(self, factor):
        """施加/还原速度爆发道具的倍率（可逆，避免永久加速）"""
        factor = max(0.1, float(factor))
        self.dx *= factor
        self.dy *= factor
        self.speed_scale *= factor
        self.clamp_speed()

    def current_speed(self):
        return math.hypot(self.dx, self.dy)

    # ------------------------------------------------------------------
    # 移动与边界
    # ------------------------------------------------------------------
    def move(self):
        """移动球"""
        # 冰冻减速：非破坏性施加在位移上，过期自动恢复（不污染 dx/dy）
        now = pygame.time.get_ticks()
        if self.slow_until and now >= self.slow_until:
            self.slow_factor = 1.0
            self.bonus_multiplier = 1.0
            self.slow_until = 0

        eff = self.slow_factor if self.slow_factor else 1.0
        self.x += self.dx * eff
        self.y += self.dy * eff

        # 拖尾记录
        self.trail.append((self.x, self.y))

        # 更新彩虹球颜色
        if self.special == 'rainbow':
            self.color_change_timer += 1
            if self.color_change_timer >= 10:  # 每10帧改变一次颜色
                self.color_index = (self.color_index + 1) % len(self.colors)
                self.color = self.colors[self.color_index]
                self.color_change_timer = 0

        # 更新炸弹球闪烁
        if self.special == 'bomb':
            self.blink_timer += 1

    def apply_slow(self, duration_ms=None, factor=None, bonus=None):
        """被冰冻球命中：减速并进入「易得分」状态"""
        self.slow_factor = FREEZE_SLOW_FACTOR if factor is None else factor
        self.bonus_multiplier = FREEZE_BONUS_MULTIPLIER if bonus is None else bonus
        self.slow_until = pygame.time.get_ticks() + (
            FREEZE_SLOW_DURATION_MS if duration_ms is None else duration_ms)

    def check_wall_collision(self):
        """检测与墙壁的碰撞并反弹

        Returns:
            bool: 是否应当计分。
                  反弹**总是**执行（否则球会卡在墙内），
                  但冷却窗口内返回 False 以抑制计分（修复 B08 卡墙角刷分）。
        """
        # 幽灵球：穿墙并从对侧出现（环形拓扑）
        if self.special == 'ghost':
            return self._ghost_wrap()

        collided = False

        # 左边界
        if self.x - self.radius <= 0:
            self.x = self.radius
            self.dx = -self.dx
            collided = True

        # 右边界
        if self.x + self.radius >= WINDOW_WIDTH:
            self.x = WINDOW_WIDTH - self.radius
            self.dx = -self.dx
            collided = True

        # 上边界
        if self.y - self.radius <= 0:
            self.y = self.radius
            self.dy = -self.dy
            collided = True

        # 下边界
        if self.y + self.radius >= WINDOW_HEIGHT:
            self.y = WINDOW_HEIGHT - self.radius
            self.dy = -self.dy
            collided = True

        if not collided:
            return False

        # 计分冷却：只抑制得分，不影响反弹
        now = pygame.time.get_ticks()
        if now - self.last_wall_hit < WALL_HIT_COOLDOWN_MS:
            return False
        self.last_wall_hit = now
        return True

    def _ghost_wrap(self):
        """幽灵球穿墙环绕，穿越即计分（受同一冷却约束）"""
        wrapped = False
        r = self.radius
        if self.x + r < 0:
            self.x = WINDOW_WIDTH + r
            wrapped = True
        elif self.x - r > WINDOW_WIDTH:
            self.x = -r
            wrapped = True
        if self.y + r < 0:
            self.y = WINDOW_HEIGHT + r
            wrapped = True
        elif self.y - r > WINDOW_HEIGHT:
            self.y = -r
            wrapped = True

        if not wrapped:
            return False
        now = pygame.time.get_ticks()
        if now - self.last_wall_hit < WALL_HIT_COOLDOWN_MS:
            return False
        self.last_wall_hit = now
        return True

    # ------------------------------------------------------------------
    # 得分
    # ------------------------------------------------------------------
    def get_wall_score(self):
        """获取撞墙得分"""
        info = self.BALL_TYPES.get(self.ball_type) or self.BALL_TYPES['normal']
        base = info['wall_score']
        # 分裂球子代得分衰减
        if self.generation > 0:
            base = base * (SPLIT_CHILD_SCORE_FACTOR ** self.generation)
        return int(max(1, round(base * self.bonus_multiplier)))

    def get_collision_score(self):
        """获取碰撞得分"""
        info = self.BALL_TYPES.get(self.ball_type) or self.BALL_TYPES['normal']
        base = info['collision_score']
        if self.generation > 0:
            base = base * (SPLIT_CHILD_SCORE_FACTOR ** self.generation)
        return int(max(1, round(base * self.bonus_multiplier)))

    def can_split(self):
        """是否还能继续分裂"""
        return self.special == 'split' and self.generation < SPLIT_GENERATION_LIMIT

    def make_child(self):
        """生成分裂子球"""
        child_radius = max(6, int(self.radius * SPLIT_CHILD_RADIUS_FACTOR))
        child = Ball(self.x, self.y, ball_type='split',
                     generation=self.generation + 1)
        child.radius = child_radius
        # 子球沿随机方向弹开，速度略快于母球
        angle = random.uniform(0, 2 * math.pi)
        spd = min(MAX_BALL_SPEED, max(MIN_BALL_SPEED, self.current_speed() * 1.05))
        child.dx = spd * math.cos(angle)
        child.dy = spd * math.sin(angle)
        child.speed_scale = self.speed_scale
        return child

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def _get_trail_surface(self, radius):
        """按 (颜色, 半径) 缓存拖尾 Surface，避免每帧新建（修复 P06 同类问题）"""
        key = (self.color, radius)
        surf = Ball._trail_cache.get(key)
        if surf is None:
            size = max(2, radius * 2)
            surf = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(surf, self.color, (size // 2, size // 2), size // 2)
            # 缓存上限保护，防止长时间游戏内存增长
            if len(Ball._trail_cache) > 400:
                Ball._trail_cache.clear()
            Ball._trail_cache[key] = surf
        return surf

    def draw_trail(self, screen, enabled=True, glow_color=None):
        """绘制拖尾（仅当球速足够时，兼顾观感与性能）"""
        if not enabled or len(self.trail) < 2:
            return
        if self.current_speed() < TRAIL_MIN_SPEED:
            return

        n = len(self.trail)
        for i, (tx, ty) in enumerate(self.trail):
            ratio = (i + 1) / n
            radius = max(2, int(self.radius * ratio * 0.7))
            surf = self._get_trail_surface(radius)
            if glow_color is not None:
                # 高连击时拖尾染成金色
                surf = surf.copy()
                surf.fill((*glow_color, 0), special_flags=pygame.BLEND_RGBA_MULT)
                surf.fill((*glow_color, 70), special_flags=pygame.BLEND_RGBA_ADD)
            else:
                surf = surf.copy()
                surf.set_alpha(int(90 * ratio))
            screen.blit(surf, (int(tx - radius), int(ty - radius)))

    def draw(self, screen, glow_radius=0, glow_color=None):
        """绘制球

        Args:
            glow_radius: 连击光晕半径增量（T2.5）
            glow_color: 光晕颜色，None 时用金色
        """
        cx, cy = int(self.x), int(self.y)

        # 连击光晕（T2.5）
        if glow_radius > 0:
            color = glow_color or GOLD
            for step, alpha in ((glow_radius + 5, 45), (glow_radius + 2, 80)):
                ring = pygame.Surface(((self.radius + step) * 2,) * 2, pygame.SRCALPHA)
                pygame.draw.circle(ring, (*color, alpha),
                                   (self.radius + step, self.radius + step),
                                   self.radius + step)
                screen.blit(ring, (cx - self.radius - step, cy - self.radius - step))

        # 幽灵球半透明
        if self.special == 'ghost':
            body = pygame.Surface((self.radius * 2 + 4,) * 2, pygame.SRCALPHA)
            pygame.draw.circle(body, (*self.color, 150),
                               (self.radius + 2, self.radius + 2), self.radius)
            screen.blit(body, (cx - self.radius - 2, cy - self.radius - 2))
        else:
            pygame.draw.circle(screen, self.color, (cx, cy), self.radius)

        # 绘制边框
        border_color = BLACK
        if self.special == 'bomb':
            # 炸弹球闪烁效果
            if (self.blink_timer // 5) % 2 == 0:
                border_color = YELLOW
        elif self.special == 'magnet':
            # 磁铁球光晕效果
            pygame.draw.circle(screen, PURPLE, (cx, cy), self.radius + 3, 2)
        elif self.special == 'rainbow':
            # 彩虹球金色边框
            border_color = GOLD
        elif self.special == 'split':
            border_color = NEON_GREEN
        elif self.special == 'ice':
            border_color = WHITE
        elif self.special == 'lightning':
            border_color = YELLOW
        elif self.special == 'ghost':
            border_color = (200, 200, 255)

        # 被冰冻减速时显示冰蓝色外圈
        if self.slow_factor < 1.0:
            pygame.draw.circle(screen, ICE_BLUE, (cx, cy), self.radius + 4, 2)

        pygame.draw.circle(screen, border_color, (cx, cy), self.radius, 2)

        # 绘制球类型标识（小字母）—— 使用 FontManager 缓存（修复 P01）
        if self.label:
            from ui.font_manager import FontManager
            font = FontManager.get(16, bold=True)
            text = font.render(self.label, True, WHITE)
            screen.blit(text, text.get_rect(center=(cx, cy)))
            # 分裂球子代显示代数
            if self.generation > 0:
                gen_font = FontManager.get(11)
                gen_text = gen_font.render(str(self.generation), True, YELLOW)
                screen.blit(gen_text, gen_text.get_rect(center=(cx, cy + self.radius + 7)))
