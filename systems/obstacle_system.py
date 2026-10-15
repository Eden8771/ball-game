"""
弹球游戏 v5.0 - 障碍物系统模块

定义移动挡板障碍物。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- 修复 `change_timer >= random.randint(180, 300)`：原实现在**每帧重新随机**阈值，
  导致变向时机抖动不定（有时 3 秒、有时 10 秒）。现改为进入时一次性确定目标值。
- 修复冷却期内不反弹导致球卡死：原实现在冷却窗口内直接 `return False`，
  反弹与分离都被跳过，球可能嵌入挡板内部无法脱出。现改为
  **反弹总是执行，冷却只抑制计分**。
- 修复碰撞冷却字典内存泄漏：`collision_cooldowns` 仅在恰好命中且过期时删除，
  未被再次命中的球 id 会永久残留。现按阈值批量清理。
- 冷却时长改用 constants.OBSTACLE_HIT_COOLDOWN_MS（约束 C4：禁止硬编码）。
- 反弹后统一 clamp_speed()，配合 MAX_BALL_SPEED 防止速度失控。
- 边界检测改为先钳位再反向，避免高速时穿透边界后反复抖动。
- update() 支持 dt 参数，使不同帧率下移动速度一致（兼容旧的无参调用）。
- 挡板增加流动光条，视觉上表达「关卡是活的」。
"""

import math
import random

import pygame

from constants import *


class MovingObstacle:
    """移动挡板障碍物"""

    def __init__(self, x, y, direction='horizontal', speed=3, width=80, height=15):
        self.x = float(x)
        self.y = float(y)
        self.width = width
        self.height = height
        self.direction = direction          # 'horizontal' or 'vertical'
        self.speed = speed
        self.dx = speed if direction == 'horizontal' else 0
        self.dy = speed if direction == 'vertical' else 0
        self.change_timer = 0

        # v4.0.5 引入的碰撞冷却：{id(ball): expire_tick}
        # 防止球在挡板与墙壁之间反复反弹导致分数暴涨
        self.collision_cooldowns = {}

        # 修复：变向阈值一次性确定，不再每帧重新随机
        self.next_change_at = random.randint(180, 300)

        # 视觉动画相位
        self._anim = random.uniform(0, math.pi * 2)

    # ------------------------------------------------------------------
    def update(self, dt=None):
        """更新障碍物位置

        Args:
            dt: 帧间隔毫秒（可选）。传入时按时间驱动移动，
                使不同帧率下速度一致；未传时退化为按帧驱动（兼容旧调用）。
        """
        step = 1.0 if dt is None else max(0.1, dt / (1000.0 / FPS))

        self.x += self.dx * step
        self.y += self.dy * step
        self._anim += (dt if dt is not None else 16) * 0.004

        # 边界检测：先钳位再反向，避免穿透后反复抖动
        if self.x <= 50:
            self.x = 50.0
            self.dx = abs(self.dx)
        elif self.x >= WINDOW_WIDTH - 50 - self.width:
            self.x = float(WINDOW_WIDTH - 50 - self.width)
            self.dx = -abs(self.dx)

        if self.y <= 50:
            self.y = 50.0
            self.dy = abs(self.dy)
        elif self.y >= WINDOW_HEIGHT - 50 - self.height:
            self.y = float(WINDOW_HEIGHT - 50 - self.height)
            self.dy = -abs(self.dy)

        # 每 3~5 秒随机改变方向（阈值已在进入时固定）
        self.change_timer += 1
        if self.change_timer >= self.next_change_at:
            if self.direction == 'horizontal':
                self.dx = -self.dx
            else:
                self.dy = -self.dy
            self.change_timer = 0
            self.next_change_at = random.randint(180, 300)

        # 批量清理过期冷却，避免字典无限增长
        if len(self.collision_cooldowns) > 48:
            now = pygame.time.get_ticks()
            self.collision_cooldowns = {
                k: v for k, v in self.collision_cooldowns.items() if v > now
            }

    # ------------------------------------------------------------------
    def draw(self, screen):
        """绘制障碍物"""
        x, y = int(self.x), int(self.y)

        # 半透明白色填充
        obstacle_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        obstacle_surface.fill((255, 255, 255, 100))

        # 流动光条，让挡板看起来是「活的」
        band_w = 12
        span = max(1, self.width - band_w - 4)
        band_pos = 2 + int((math.sin(self._anim) * 0.5 + 0.5) * span)
        pygame.draw.rect(obstacle_surface, (200, 230, 255, 150),
                         (band_pos, 2, band_w, self.height - 4), border_radius=3)
        screen.blit(obstacle_surface, (x, y))

        # 灰色边框
        pygame.draw.rect(screen, GRAY, (x, y, self.width, self.height), 2)

    # ------------------------------------------------------------------
    def check_collision(self, ball):
        """检测与球的碰撞

        冷却机制（v4.0.5 引入）：球在挡板与墙壁之间反复反弹时，
        每次反弹都会触发碰撞得分形成无限循环。此处用冷却抑制计分。

        **重要**：反弹与分离总是执行，冷却只抑制计分与事件上报。
        原实现在冷却窗口内直接 return，导致反弹被跳过、球可能嵌入挡板卡死。

        Args:
            ball: Ball对象

        Returns:
            bool: 是否发生「应当计分」的有效碰撞
        """
        # 简单的矩形-圆形碰撞检测
        closest_x = max(self.x, min(ball.x, self.x + self.width))
        closest_y = max(self.y, min(ball.y, self.y + self.height))

        distance_x = ball.x - closest_x
        distance_y = ball.y - closest_y
        distance = math.hypot(distance_x, distance_y)

        if distance >= ball.radius:
            return False

        # ---- 发生物理接触：先执行反弹与分离（不受冷却影响）----
        if distance < 1e-6:
            # 球心在挡板内部：沿主轴反向并从最近的上/下面推出
            if abs(ball.dy) >= abs(ball.dx):
                ball.dy = -ball.dy
            else:
                ball.dx = -ball.dx
            if ball.y < self.y + self.height / 2:
                ball.y = self.y - ball.radius - 1
            else:
                ball.y = self.y + self.height + ball.radius + 1
        else:
            # 反弹球（按最近面判断，用绝对值赋值避免方向翻转错误）
            if abs(distance_x) > abs(distance_y):
                ball.dx = abs(ball.dx) * (1 if distance_x > 0 else -1)
            else:
                ball.dy = abs(ball.dy) * (1 if distance_y > 0 else -1)

            # 分离重叠
            overlap = ball.radius - distance
            ball.x += (distance_x / distance) * overlap
            ball.y += (distance_y / distance) * overlap

        if hasattr(ball, 'clamp_speed'):
            ball.clamp_speed()

        # ---- 计分冷却 ----
        current_time = pygame.time.get_ticks()
        ball_id = id(ball)
        expire = self.collision_cooldowns.get(ball_id)
        if expire is not None:
            if current_time < expire:
                return False          # 反弹已执行，但本次不计分
            del self.collision_cooldowns[ball_id]

        self.collision_cooldowns[ball_id] = current_time + OBSTACLE_HIT_COOLDOWN_MS
        return True
