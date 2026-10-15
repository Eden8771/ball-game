"""
弹球游戏 v5.0 - 关卡机关系统（T3.2）

5 种动态机关，按关卡进度逐步解锁，让「第 10 关和第 1 关看起来一样」成为历史。

| 机关 | 出现关卡 | 机制 |
|---|---|---|
| 加速带 | 2+ | 球经过时速度 ×1.4，该次得分 ×1.2 |
| 传送门 | 3+ | 成对出现，球进入一个从另一个以相同速率射出 |
| 易碎砖块 | 4+ | 需撞击 3 次碎裂，每次 +25，碎裂 +150 且 30% 掉道具 |
| 计分环 | 5+ | 球穿过圆环 +80，每 4 秒随机换位 |
| 尖刺区 | 6+ | 边缘尖刺触之即毁球（风险），区域内碰撞得分 ×2.5（收益） |

统一交互协议：
    element.interact(ball) -> dict | None
返回字典描述发生的事件，由 main.py 解释执行（保持逻辑决策集中在主循环）：
    {
        'type': 'portal'|'boost'|'brick_hit'|'brick_break'|'ring_score'|'spike_kill',
        'score': int,                # 应加分数
        'position': (x, y),          # 特效位置
        'color': tuple,              # 特效颜色
        'sound': str,                # 音效 ID
        'destroy_ball': bool,        # 是否销毁该球
        'teleport_to': (x, y),       # 传送目标（仅 portal）
        'drop_powerup': bool,        # 是否掉落道具（仅 brick_break）
        'score_mult': float,         # 后续得分倍率（仅 boost）
    }
"""

import math
import random

import pygame

from constants import *


class LevelElement:
    """关卡机关基类"""

    KIND = 'base'

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.alive = True
        self._cooldowns = {}       # {id(ball): expire_tick} 防止同球反复触发
        self._anim = 0

    # ------------------------------------------------------------------
    def update(self, dt):
        self._anim += dt
        self._purge_cooldowns()

    def _purge_cooldowns(self):
        """清理过期冷却记录，避免长时间游戏内存增长"""
        if len(self._cooldowns) > 64:
            now = pygame.time.get_ticks()
            self._cooldowns = {k: v for k, v in self._cooldowns.items() if v > now}

    def on_cooldown(self, ball, ms):
        """设置并检查单球冷却"""
        now = pygame.time.get_ticks()
        bid = id(ball)
        expire = self._cooldowns.get(bid)
        if expire is not None and now < expire:
            return True
        self._cooldowns[bid] = now + ms
        return False

    def draw(self, screen):
        raise NotImplementedError

    def interact(self, ball):
        return None

    # ------------------------------------------------------------------
    @staticmethod
    def _circle_rect_hit(ball, rx, ry, rw, rh):
        """圆-矩形相交检测，返回 (是否相交, 最近点, 重叠深度向量)"""
        closest_x = max(rx, min(ball.x, rx + rw))
        closest_y = max(ry, min(ball.y, ry + rh))
        dx = ball.x - closest_x
        dy = ball.y - closest_y
        dist = math.hypot(dx, dy)
        return dist < ball.radius, closest_x, closest_y, dx, dy, dist

    @staticmethod
    def _reflect_off_rect(ball, closest_x, closest_y, dx, dy, dist):
        """把球从矩形表面反弹并分离重叠"""
        if dist < 1e-6:
            # 球心在矩形内部：沿最近边推出
            ball.dy = -ball.dy if abs(ball.dy) > abs(ball.dx) else ball.dy
            ball.dx = -ball.dx
            ball.y = closest_y + (ball.radius + 1) * (1 if ball.y < closest_y else -1)
            return
        nx, ny = dx / dist, dy / dist
        # 判断撞击面：法线更接近水平则翻转 dx
        if abs(nx) > abs(ny):
            ball.dx = abs(ball.dx) * (1 if nx > 0 else -1)
        else:
            ball.dy = abs(ball.dy) * (1 if ny > 0 else -1)
        overlap = ball.radius - dist
        if overlap > 0:
            ball.x += nx * overlap
            ball.y += ny * overlap
        if hasattr(ball, 'clamp_speed'):
            ball.clamp_speed()


class BoostPad(LevelElement):
    """加速带：箭头流光带，球经过时提速并给该次得分加成"""

    KIND = 'boost'

    def __init__(self, x, y, width=90, height=22, horizontal=True):
        super().__init__(x, y)
        self.width = width
        self.height = height
        self.horizontal = horizontal
        self._flow = 0.0

    def update(self, dt):
        super().update(dt)
        self._flow = (self._flow + dt * 0.004) % 1.0

    def draw(self, screen):
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.rect(surf, (255, 200, 60, 70), (0, 0, self.width, self.height),
                         border_radius=6)
        pygame.draw.rect(surf, (255, 200, 60, 200), (0, 0, self.width, self.height),
                         width=2, border_radius=6)
        # 流光箭头
        count = 4
        for i in range(count):
            t = (self._flow + i / count) % 1.0
            if self.horizontal:
                ax = int(t * self.width)
                pts = [(ax - 6, self.height // 2 - 5),
                       (ax + 4, self.height // 2),
                       (ax - 6, self.height // 2 + 5)]
            else:
                ay = int(t * self.height)
                pts = [(self.width // 2 - 5, ay - 6),
                       (self.width // 2, ay + 4),
                       (self.width // 2 + 5, ay - 6)]
            alpha = int(230 * (1 - abs(t - 0.5) * 1.2))
            if alpha > 0:
                pygame.draw.polygon(surf, (255, 240, 150, max(0, min(255, alpha))), pts)
        screen.blit(surf, (int(self.x), int(self.y)))

    def interact(self, ball):
        hit, cx, cy, dx, dy, dist = self._circle_rect_hit(
            ball, self.x, self.y, self.width, self.height)
        if not hit:
            return None
        if self.on_cooldown(ball, 400):
            return None
        # 提速（受 MAX_BALL_SPEED 约束）
        speed = math.hypot(ball.dx, ball.dy)
        target = min(MAX_BALL_SPEED, speed * BOOST_SPEED_MULTIPLIER)
        if speed > 1e-6:
            ball.dx = ball.dx / speed * target
            ball.dy = ball.dy / speed * target
        ball.speed_boost_mult = BOOST_SCORE_MULTIPLIER
        return {
            'type': 'boost',
            'score': 0,
            'position': (ball.x, ball.y),
            'color': YELLOW,
            'sound': 'boost',
            'destroy_ball': False,
            'score_mult': BOOST_SCORE_MULTIPLIER,
        }


class Portal(LevelElement):
    """传送门：成对出现（蓝/橙），球进入一个从另一个射出"""

    KIND = 'portal'
    RADIUS = 22

    def __init__(self, x, y, color=BLUE, index=0):
        super().__init__(x, y)
        self.radius = self.RADIUS
        self.color = color
        self.index = index
        self.link = None          # 配对的另一扇门
        self._spin = 0.0

    def update(self, dt):
        super().update(dt)
        self._spin = (self._spin + dt * 0.003) % (2 * math.pi)

    def draw(self, screen):
        cx, cy = int(self.x), int(self.y)
        # 外环（旋转虚线）
        segs = 10
        for i in range(segs):
            if i % 2:
                continue
            a1 = self._spin + i / segs * 2 * math.pi
            a2 = a1 + math.pi / segs * 0.9
            pygame.draw.arc(screen, self.color,
                            (cx - self.radius - 4, cy - self.radius - 4,
                             (self.radius + 4) * 2, (self.radius + 4) * 2),
                            a1, a2, 3)
        # 内部漩涡
        inner = pygame.Surface((self.radius * 2, self.radius * 2), pygame.SRCALPHA)
        for r_off in range(0, self.radius, 5):
            r = self.radius - r_off
            alpha = int(70 + r_off * 5)
            pygame.draw.circle(inner, (*self.color, min(200, alpha)),
                               (self.radius, self.radius), max(1, r), 2)
        screen.blit(inner, (cx - self.radius, cy - self.radius))

    def interact(self, ball):
        if self.link is None:
            return None
        dist = math.hypot(ball.x - self.x, ball.y - self.y)
        if dist > self.radius + ball.radius * 0.4:
            return None
        if self.on_cooldown(ball, 600):
            return None
        # 也从配对门的冷却中排除，避免立刻被送回
        self.link.on_cooldown(ball, 700)

        # 保留速率与方向，从配对门射出并沿方向推出少许
        speed = math.hypot(ball.dx, ball.dy)
        if speed < 1e-6:
            angle = random.uniform(0, 2 * math.pi)
            ball.dx = MIN_BALL_SPEED * math.cos(angle)
            ball.dy = MIN_BALL_SPEED * math.sin(angle)
            speed = MIN_BALL_SPEED
        nx, ny = ball.dx / speed, ball.dy / speed
        offset = self.link.radius + ball.radius + 3
        ball.x = self.link.x + nx * offset
        ball.y = self.link.y + ny * offset
        # 确保不越界
        ball.x = max(ball.radius, min(WINDOW_WIDTH - ball.radius, ball.x))
        ball.y = max(ball.radius, min(WINDOW_HEIGHT - ball.radius, ball.y))
        ball.trail.clear()        # 清空拖尾，避免画出横跨屏幕的长线

        return {
            'type': 'portal',
            'score': 5,
            'position': (self.link.x, self.link.y),
            'color': self.link.color,
            'sound': 'portal',
            'destroy_ball': False,
            'teleport_to': (ball.x, ball.y),
        }


class Brick(LevelElement):
    """易碎砖块：需撞击 BRICK_HP 次碎裂，裂纹随受损程度递增"""

    KIND = 'brick'

    def __init__(self, x, y, width=54, height=26):
        super().__init__(x, y)
        self.width = width
        self.height = height
        self.hp = BRICK_HP
        self.max_hp = BRICK_HP
        # 预生成裂纹折线，避免每帧随机抖动
        self._cracks = [self._make_crack() for _ in range(self.max_hp)]

    def _make_crack(self):
        pts = [(random.randint(2, self.width - 2), 0)]
        for _ in range(3):
            pts.append((random.randint(2, self.width - 2),
                        random.randint(2, self.height - 2)))
        pts.append((random.randint(2, self.width - 2), self.height))
        return pts

    def draw(self, screen):
        damage = 1 - self.hp / self.max_hp
        base = (
            int(150 + damage * 60),
            int(110 - damage * 60),
            int(80 - damage * 40),
        )
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*base, 230), (0, 0, self.width, self.height),
                         border_radius=3)
        pygame.draw.rect(surf, (255, 235, 200, 200), (0, 0, self.width, self.height),
                         width=2, border_radius=3)
        # 高光
        pygame.draw.line(surf, (255, 255, 255, 70), (2, 3), (self.width - 3, 3), 2)
        # 裂纹（按已损失血量显示）
        for i in range(self.max_hp - self.hp):
            if i < len(self._cracks):
                pygame.draw.lines(surf, (40, 20, 10, 220), False, self._cracks[i], 2)
        screen.blit(surf, (int(self.x), int(self.y)))

    def interact(self, ball):
        # 碎裂后必须停止响应：否则已死亡的砖块会持续触发 brick_break（每次 +150 分），
        # 形成无限刷分。纵深防御——不依赖调用方过滤 alive。
        if not self.alive:
            return None

        hit, cx, cy, dx, dy, dist = self._circle_rect_hit(
            ball, self.x, self.y, self.width, self.height)
        if not hit:
            return None
        if self.on_cooldown(ball, 180):
            return None

        self._reflect_off_rect(ball, cx, cy, dx, dy, dist)
        self.hp -= 1

        if self.hp <= 0:
            self.alive = False
            self.hp = 0
            return {
                'type': 'brick_break',
                'score': BRICK_BREAK_SCORE,
                'position': (self.x + self.width / 2, self.y + self.height / 2),
                'color': ORANGE,
                'sound': 'brick_break',
                'destroy_ball': False,
                'drop_powerup': random.random() < BRICK_DROP_CHANCE,
                'shake': SHAKE_OBSTACLE,
            }
        return {
            'type': 'brick_hit',
            'score': BRICK_HIT_SCORE,
            'position': (cx, cy),
            'color': ORANGE,
            'sound': 'brick_crack',
            'destroy_ball': False,
            'shake': 1.5,
        }


class ScoreRing(LevelElement):
    """计分环：球穿过圆环 +80，每 SCORE_RING_MOVE_INTERVAL_MS 随机换位"""

    KIND = 'ring'

    def __init__(self, x, y, radius=34):
        super().__init__(x, y)
        self.radius = radius
        self.inner = radius - 9
        self._move_timer = 0
        self._pulse = 0.0

    def update(self, dt):
        super().update(dt)
        self._move_timer += dt
        self._pulse = (self._pulse + dt * 0.004) % (2 * math.pi)
        if self._move_timer >= SCORE_RING_MOVE_INTERVAL_MS:
            self._move_timer = 0
            self.relocate()

    def relocate(self):
        margin = self.radius + 40
        self.x = random.randint(int(margin), int(WINDOW_WIDTH - margin))
        self.y = random.randint(int(margin + 40), int(WINDOW_HEIGHT - margin))
        self._cooldowns.clear()

    def draw(self, screen):
        cx, cy = int(self.x), int(self.y)
        glow = 0.5 + 0.5 * math.sin(self._pulse)
        # 外层金色光环
        pygame.draw.circle(screen, (255, 215, 0), (cx, cy), self.radius, 3)
        # 内层旋转虚线
        segs = 12
        rot = self._pulse * 0.5
        for i in range(segs):
            if i % 2:
                continue
            a1 = rot + i / segs * 2 * math.pi
            a2 = a1 + math.pi / segs * 0.8
            pygame.draw.arc(screen, (255, int(235 * glow + 20), 120),
                            (cx - self.inner, cy - self.inner,
                             self.inner * 2, self.inner * 2), a1, a2, 2)
        # 中心微光
        core = pygame.Surface((self.inner * 2, self.inner * 2), pygame.SRCALPHA)
        pygame.draw.circle(core, (255, 235, 150, int(45 * glow + 20)),
                           (self.inner, self.inner), self.inner)
        screen.blit(core, (cx - self.inner, cy - self.inner))

    def interact(self, ball):
        dist = math.hypot(ball.x - self.x, ball.y - self.y)
        if dist > self.inner:
            return None
        if self.on_cooldown(ball, 500):
            return None
        return {
            'type': 'ring_score',
            'score': SCORE_RING_VALUE,
            'position': (self.x, self.y),
            'color': GOLD,
            'sound': 'ring_score',
            'destroy_ball': False,
            'shake': 2.0,
        }


class SpikeZone(LevelElement):
    """尖刺区：边缘尖刺触之即毁球（风险），区域内碰撞得分 ×2.5（收益）

    设计说明：原方案「球进入即销毁」与「区域内碰撞 ×2.5」自相矛盾——
    球一进就死就不可能产生区域内碰撞。此处重新设计为**边缘致命、内部增益**：
    尖刺排列在圆周上，球可在区域内部安全弹跳并享受 ×2.5 得分，
    但一旦碰到边缘尖刺即被销毁。风险与收益同时成立。
    """

    KIND = 'spike'

    def __init__(self, x, y, radius=70):
        super().__init__(x, y)
        self.radius = radius
        self.spike_count = max(10, int(radius / 5))
        self.spike_len = 13
        self._pulse = 0.0
        # 预计算尖刺角度
        self._angles = [i / self.spike_count * 2 * math.pi
                        for i in range(self.spike_count)]

    def update(self, dt):
        super().update(dt)
        self._pulse = (self._pulse + dt * 0.005) % (2 * math.pi)

    def contains(self, ball):
        """球心是否在增益区内（不含尖刺尖端）"""
        return math.hypot(ball.x - self.x, ball.y - self.y) < self.radius - self.spike_len

    def draw(self, screen):
        cx, cy = int(self.x), int(self.y)
        glow = 0.5 + 0.5 * math.sin(self._pulse)

        # 危险区域底色
        zone = pygame.Surface((self.radius * 2 + 4,) * 2, pygame.SRCALPHA)
        pygame.draw.circle(zone, (200, 30, 30, int(40 + 25 * glow)),
                           (self.radius + 2, self.radius + 2), self.radius)
        screen.blit(zone, (cx - self.radius - 2, cy - self.radius - 2))

        # 边缘尖刺（三角形阵列）
        inner_r = self.radius - self.spike_len
        for a in self._angles:
            tip_x = cx + math.cos(a) * self.radius
            tip_y = cy + math.sin(a) * self.radius
            base_a1 = a + math.pi / self.spike_count * 0.75
            base_a2 = a - math.pi / self.spike_count * 0.75
            b1 = (cx + math.cos(base_a1) * inner_r, cy + math.sin(base_a1) * inner_r)
            b2 = (cx + math.cos(base_a2) * inner_r, cy + math.sin(base_a2) * inner_r)
            pygame.draw.polygon(screen, (255, int(60 + 40 * glow), 60),
                                [(tip_x, tip_y), b1, b2])

        # 内圈虚线 + 倍率提示
        pygame.draw.circle(screen, (255, 120, 120), (cx, cy), int(inner_r), 2)
        try:
            from ui.font_manager import FontManager
            label = FontManager.render("×2.5", 15, (255, 200, 200), bold=True)
            screen.blit(label, label.get_rect(center=(cx, cy)))
        except Exception:
            pass

    def interact(self, ball):
        dist = math.hypot(ball.x - self.x, ball.y - self.y)
        # 碰到尖刺带（inner_r ~ radius）→ 销毁球
        inner_r = self.radius - self.spike_len
        if inner_r <= dist <= self.radius + ball.radius * 0.5:
            return {
                'type': 'spike_kill',
                'score': 0,
                'position': (ball.x, ball.y),
                'color': DANGER_RED,
                'sound': 'spike',
                'destroy_ball': True,
                'shake': 6.0,
            }
        return None


# ----------------------------------------------------------------------
# 生成
# ----------------------------------------------------------------------
def generate_level_elements(level, mode='level'):
    """根据关卡生成机关

    禅模式与限时模式不生成尖刺区（避免无谓的球损失）。
    """
    elements = []
    if mode in ('zen',):
        return elements

    cx, cy = WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2

    def far_from_center(x, y, margin=120):
        """避免机关压在屏幕正中（那里是玩家视线焦点，且易与 HUD 重叠）"""
        return abs(x - cx) > margin or abs(y - cy) > margin

    def random_pos(margin=70):
        for _ in range(24):
            x = random.randint(margin, WINDOW_WIDTH - margin)
            y = random.randint(margin + 30, WINDOW_HEIGHT - margin)
            if far_from_center(x, y, 90):
                return x, y
        return random.randint(margin, WINDOW_WIDTH - margin), \
               random.randint(margin + 30, WINDOW_HEIGHT - margin)

    # 加速带：2 关起，1~2 个
    if level >= 2:
        for _ in range(min(2, 1 + (level - 2) // 4)):
            x, y = random_pos(90)
            horizontal = random.random() < 0.6
            elements.append(BoostPad(x, y,
                                     width=90 if horizontal else 24,
                                     height=24 if horizontal else 90,
                                     horizontal=horizontal))

    # 传送门：3 关起，1 对（高关卡 2 对）
    if level >= 3:
        pairs = min(2, 1 + (level - 3) // 5)
        for _ in range(pairs):
            ax, ay = random_pos(100)
            for _attempt in range(20):
                bx, by = random_pos(100)
                if math.hypot(ax - bx, ay - by) > 240:
                    break
            p1 = Portal(ax, ay, color=(80, 160, 255), index=0)
            p2 = Portal(bx, by, color=(255, 160, 80), index=1)
            p1.link = p2
            p2.link = p1
            elements.extend([p1, p2])

    # 易碎砖块：4 关起
    if level >= 4:
        count = min(5, 2 + (level - 4) // 2)
        for _ in range(count):
            x, y = random_pos(70)
            elements.append(Brick(x, y))

    # 计分环：5 关起
    if level >= 5:
        for _ in range(min(2, 1 + (level - 5) // 4)):
            x, y = random_pos(90)
            elements.append(ScoreRing(x, y))

    # 尖刺区：6 关起（禅/限时模式不生成）
    if level >= 6 and mode == 'level':
        for _ in range(min(2, 1 + (level - 6) // 4)):
            x = random.randint(120, WINDOW_WIDTH - 120)
            y = random.randint(150, WINDOW_HEIGHT - 120)
            elements.append(SpikeZone(x, y, radius=random.randint(58, 76)))

    return elements


def spike_bonus_active(elements, ball):
    """判断球是否处于任一尖刺区的增益范围内（供 main.py 计算得分倍率）"""
    for e in elements:
        if e.KIND == 'spike' and e.alive and e.contains(ball):
            return True
    return False
