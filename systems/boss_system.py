"""
弹球游戏 v5.0 - Boss 系统（T3.3）

每 BOSS_EVERY_N_LEVELS 关出现一次（第 5、10、15… 关），替代部分普通障碍物。

设计要点：
- 血量随关卡增长：BOSS_HP_BASE + level × BOSS_HP_PER_LEVEL
- 每次球碰撞 -1 HP，+BOSS_HIT_SCORE 分，触发震动与击中停顿（打击感核心）
- 移动速度随血量降低而**加快**（残血狂暴），制造后期压迫感
- 血量每降 25% 发射一个「干扰球」，撞击玩家球会将其击退且不计分
- 击破：必掉 2 个稀有以上道具 + 奖励 level × BOSS_REWARD_LEVEL_MULT 分
- 超时：BOSS_TIMEOUT_MS 内未击破则逃逸并扣 BOSS_TIMEOUT_PENALTY 分，
  避免卡关死循环
"""

import math
import random

import pygame

from constants import *


class InterferenceBall:
    """Boss 发射的干扰球

    撞击玩家的球会将其击退（改变速度方向），本身不计分、不可被摧毁，
    存在一段时间后自动消失。
    """

    def __init__(self, x, y, dx, dy, radius=11, lifetime=9000):
        self.x = float(x)
        self.y = float(y)
        self.dx = dx
        self.dy = dy
        self.radius = radius
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self._pulse = random.uniform(0, math.pi * 2)
        self._hit_cooldowns = {}

    def update(self, dt):
        self.lifetime -= dt
        self._pulse += dt * 0.008

        self.x += self.dx
        self.y += self.dy

        # 边界反弹
        if self.x - self.radius <= 0 or self.x + self.radius >= WINDOW_WIDTH:
            self.dx = -self.dx
            self.x = max(self.radius, min(WINDOW_WIDTH - self.radius, self.x))
        if self.y - self.radius <= 0 or self.y + self.radius >= WINDOW_HEIGHT:
            self.y = max(self.radius, min(WINDOW_HEIGHT - self.radius, self.y))
            self.dy = -self.dy

        now = pygame.time.get_ticks()
        self._hit_cooldowns = {k: v for k, v in self._hit_cooldowns.items() if v > now}

        return self.lifetime > 0

    def hit_ball(self, ball):
        """检测是否撞到玩家的球；命中则击退（不计分）"""
        dist = math.hypot(ball.x - self.x, ball.y - self.y)
        if dist > self.radius + ball.radius:
            return False

        bid = id(ball)
        now = pygame.time.get_ticks()
        if self._hit_cooldowns.get(bid, 0) > now:
            return False
        self._hit_cooldowns[bid] = now + 500

        # 击退：把球沿撞击方向推开，并保留部分原速
        if dist < 1e-6:
            nx, ny = 1.0, 0.0
            dist = 1e-6
        else:
            nx, ny = (ball.x - self.x) / dist, (ball.y - self.y) / dist

        speed = math.hypot(ball.dx, ball.dy)
        knockback = max(4.0, speed * 0.9)
        ball.dx = nx * knockback
        ball.dy = ny * knockback

        overlap = self.radius + ball.radius - dist
        if overlap > 0:
            ball.x += nx * overlap
            ball.y += ny * overlap
        if hasattr(ball, 'clamp_speed'):
            ball.clamp_speed()
        return True

    def draw(self, screen):
        alpha = 255 if self.lifetime > 1500 else int(255 * self.lifetime / 1500)
        alpha = max(30, alpha)
        pulse = 0.5 + 0.5 * math.sin(self._pulse)
        r = self.radius

        surf = pygame.Surface((r * 2 + 8,) * 2, pygame.SRCALPHA)
        c = r + 4
        # 外发光
        pygame.draw.circle(surf, (255, 80, 80, int(60 * pulse)), (c, c), r + 4)
        # 本体
        pygame.draw.circle(surf, (220, 60, 60, alpha), (c, c), r)
        pygame.draw.circle(surf, (255, 200, 200, alpha), (c, c), r, 2)
        # 警示叉
        pygame.draw.line(surf, (255, 240, 240, alpha),
                         (c - r // 2, c - r // 2), (c + r // 2, c + r // 2), 2)
        pygame.draw.line(surf, (255, 240, 240, alpha),
                         (c + r // 2, c - r // 2), (c - r // 2, c + r // 2), 2)
        screen.blit(surf, (int(self.x - c), int(self.y - c)))


class Boss:
    """Boss 挡板

    形态：宽大的横向挡板，在屏幕上半区水平往复移动。
    与普通障碍物的区别：有血量、会反击、击破有高额奖励。
    """

    def __init__(self, level):
        self.level = level
        self.max_hp = BOSS_HP_BASE + level * BOSS_HP_PER_LEVEL
        self.hp = self.max_hp
        self.alive = True
        self.escaped = False
        self.defeated = False

        # 尺寸随血量略微缩小，视觉上表达「被削弱」
        self.width = 130
        self.height = 26
        self.x = float(WINDOW_WIDTH // 2 - self.width // 2)
        self.y = 110.0

        self.base_speed = min(4.5, 1.8 + level * 0.12)
        self.dx = self.base_speed * random.choice([-1, 1])

        # 超时逃逸
        self.time_limit_ms = BOSS_TIMEOUT_MS
        self.elapsed_ms = 0

        # 血量阶段（每降 25% 反击一次）
        self._next_phase_index = 0

        # 反击弹
        self.interference_balls = []

        # 受击闪烁
        self._hit_flash = 0
        self._anim = 0.0
        self._cooldowns = {}

        # 击破奖励（由 main.py 读取后发放）
        self.reward_score = level * BOSS_REWARD_LEVEL_MULT
        self.pending_drops = 0

    # ------------------------------------------------------------------
    def remaining_seconds(self):
        return max(0, int(math.ceil((self.time_limit_ms - self.elapsed_ms) / 1000)))

    def hp_ratio(self):
        return max(0.0, self.hp / max(1, self.max_hp))

    def current_speed(self):
        """残血狂暴：血量越低移动越快（最多 ×1.9）"""
        rage = 1.0 + (1.0 - self.hp_ratio()) * 0.9
        return self.base_speed * rage

    # ------------------------------------------------------------------
    def update(self, dt):
        """推进 Boss 状态

        Returns:
            dict | None: 超时逃逸事件
        """
        if not self.alive:
            # 仍需推进干扰球
            self.interference_balls[:] = [b for b in self.interference_balls
                                          if b.update(dt)]
            return None

        self.elapsed_ms += dt
        self._anim += dt * 0.004
        if self._hit_flash > 0:
            self._hit_flash -= dt

        # 移动（速度随血量加快）
        speed = self.current_speed()
        self.x += speed * (1 if self.dx > 0 else -1)

        # 边界反弹
        if self.x <= 60:
            self.x = 60
            self.dx = abs(self.dx)
        elif self.x + self.width >= WINDOW_WIDTH - 60:
            self.x = WINDOW_WIDTH - 60 - self.width
            self.dx = -abs(self.dx)

        # 冷却清理
        now = pygame.time.get_ticks()
        self._cooldowns = {k: v for k, v in self._cooldowns.items() if v > now}

        # 干扰球推进
        self.interference_balls[:] = [b for b in self.interference_balls
                                      if b.update(dt)]

        # 超时逃逸
        if self.elapsed_ms >= self.time_limit_ms:
            self.alive = False
            self.escaped = True
            return {
                'type': 'boss_escaped',
                'score': -BOSS_TIMEOUT_PENALTY,
                'position': (self.x + self.width / 2, self.y),
                'color': DANGER_RED,
                'sound': 'gameover',
                'shake': 10.0,
            }
        return None

    # ------------------------------------------------------------------
    def check_phase(self):
        """检查是否触发新的血量阶段（每降 25% 反击一次）

        Returns:
            bool: 是否触发了反击
        """
        if not self.alive:
            return False
        ratio = self.hp_ratio()
        while (self._next_phase_index < len(BOSS_HP_PHASES)
               and ratio <= BOSS_HP_PHASES[self._next_phase_index]):
            self._next_phase_index += 1
            self.spawn_interference()
            return True
        return False

    def spawn_interference(self):
        """从 Boss 中心向随机方向发射干扰球"""
        cx = self.x + self.width / 2
        cy = self.y + self.height
        angle = random.uniform(math.pi * 0.15, math.pi * 0.85)   # 朝下方扇形
        speed = random.uniform(3.2, 4.6)
        ball = InterferenceBall(cx, cy,
                                math.cos(angle) * speed,
                                math.sin(angle) * speed)
        self.interference_balls.append(ball)

    # ------------------------------------------------------------------
    def hit(self, ball):
        """球击中 Boss

        Returns:
            dict | None: 事件描述（含是否击破）
        """
        if not self.alive:
            return None

        bid = id(ball)
        now = pygame.time.get_ticks()
        if self._cooldowns.get(bid, 0) > now:
            return None

        # 矩形-圆形碰撞
        closest_x = max(self.x, min(ball.x, self.x + self.width))
        closest_y = max(self.y, min(ball.y, self.y + self.height))
        dx = ball.x - closest_x
        dy = ball.y - closest_y
        dist = math.hypot(dx, dy)
        if dist >= ball.radius:
            return None

        self._cooldowns[bid] = now + OBSTACLE_HIT_COOLDOWN_MS

        # 反弹球（按最近面判断）
        if dist < 1e-6:
            ball.dy = abs(ball.dy) if ball.y > self.y else -abs(ball.dy)
            ball.y = self.y + self.height + ball.radius + 1
        else:
            nx, ny = dx / dist, dy / dist
            if abs(nx) > abs(ny):
                ball.dx = abs(ball.dx) * (1 if nx > 0 else -1)
            else:
                ball.dy = abs(ball.dy) * (1 if ny > 0 else -1)
            overlap = ball.radius - dist
            ball.x += nx * overlap
            ball.y += ny * overlap
        if hasattr(ball, 'clamp_speed'):
            ball.clamp_speed()

        # 扣血
        self.hp -= 1
        self._hit_flash = 120

        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            self.defeated = True
            self.pending_drops = 2
            return {
                'type': 'boss_defeated',
                'score': self.reward_score,
                'position': (self.x + self.width / 2, self.y + self.height / 2),
                'color': GOLD,
                'sound': 'boss_dead',
                'destroy_ball': False,
                'shake': SHAKE_BOSS_DEAD,
                'hitstop': HITSTOP_FRAMES_BIG,
                'drop_powerups': 2,
            }

        return {
            'type': 'boss_hit',
            'score': BOSS_HIT_SCORE,
            'position': (closest_x, closest_y),
            'color': DANGER_RED,
            'sound': 'boss_hit',
            'destroy_ball': False,
            'shake': BOSS_SHAKE,
            'hitstop': HITSTOP_FRAMES_SMALL,
        }

    # ------------------------------------------------------------------
    def draw(self, screen):
        if not self.alive:
            # 击破后仅绘制残留的干扰球
            for b in self.interference_balls:
                b.draw(screen)
            return

        x, y = int(self.x), int(self.y)
        flashing = self._hit_flash > 0 and int(self._hit_flash // 40) % 2 == 0

        body = pygame.Surface((self.width, self.height), pygame.SRCALPHA)

        # 主体（受击时变白闪烁）
        if flashing:
            body.fill((255, 255, 255, 245))
        else:
            # 血量越低颜色越红
            ratio = self.hp_ratio()
            r = int(120 + (1 - ratio) * 120)
            g = int(60 * ratio + 20)
            b = int(70 * ratio + 30)
            body.fill((r, g, b, 235))

        pygame.draw.rect(body, (255, 215, 0, 230), (0, 0, self.width, self.height),
                         width=3, border_radius=6)

        # 内部能量纹路（流动）
        for i in range(5):
            t = (self._anim * 0.6 + i / 5.0) % 1.0
            lx = int(t * self.width)
            pygame.draw.line(body, (255, 240, 180, 110),
                             (lx, 4), (lx, self.height - 4), 2)

        # 顶部血量微缩条（让玩家不用抬头看 HUD）
        bar_w = self.width - 12
        bar_x, bar_y = 6, self.height - 7
        pygame.draw.rect(body, (20, 20, 25, 200), (bar_x, bar_y, bar_w, 4))
        fill = max(0, int(bar_w * self.hp_ratio()))
        if fill:
            pygame.draw.rect(body, (255, 70, 70, 235), (bar_x, bar_y, fill, 4))

        screen.blit(body, (x, y))

        # 狂暴提示（血量 < 40% 时外发光）
        if self.hp_ratio() < 0.4:
            pulse = 0.5 + 0.5 * math.sin(self._anim * 3)
            glow = pygame.Surface((self.width + 16, self.height + 16), pygame.SRCALPHA)
            pygame.draw.rect(glow, (255, 60, 60, int(70 * pulse)),
                             (0, 0, self.width + 16, self.height + 16),
                             width=3, border_radius=9)
            screen.blit(glow, (x - 8, y - 8))

        for b in self.interference_balls:
            b.draw(screen)


def should_spawn_boss(level, mode='level'):
    """判断该关卡是否出现 Boss"""
    if mode != 'level':
        return False
    return level >= BOSS_MIN_LEVEL and level % BOSS_EVERY_N_LEVELS == 0
