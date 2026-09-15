"""
弹球游戏 v3.2 - 障碍物系统模块
定义移动障碍物
"""

import pygame
import random
import math
from constants import *


class MovingObstacle:
    """移动挡板障碍物"""
    
    def __init__(self, x, y, direction='horizontal', speed=3):
        self.x = x
        self.y = y
        self.width = 80
        self.height = 15
        self.direction = direction  # 'horizontal' or 'vertical'
        self.speed = speed
        self.dx = speed if direction == 'horizontal' else 0
        self.dy = speed if direction == 'vertical' else 0
        self.change_timer = 0
        self.collision_cooldowns = {}  # v4.0.5修复：记录每个球的碰撞冷却时间 {ball_id: cooldown_time}

    def update(self):
        """更新障碍物位置"""
        self.x += self.dx
        self.y += self.dy
        
        # 边界检测
        if self.x <= 50 or self.x >= WINDOW_WIDTH - 50 - self.width:
            self.dx = -self.dx
        if self.y <= 50 or self.y >= WINDOW_HEIGHT - 50 - self.height:
            self.dy = -self.dy
        
        # 每3-5秒随机改变方向
        self.change_timer += 1
        if self.change_timer >= random.randint(180, 300):  # 3-5秒@60fps
            if self.direction == 'horizontal':
                self.dx = -self.dx
            else:
                self.dy = -self.dy
            self.change_timer = 0
    
    def draw(self, screen):
        """绘制障碍物"""
        # 半透明白色填充
        obstacle_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        obstacle_surface.fill((255, 255, 255, 100))
        screen.blit(obstacle_surface, (int(self.x), int(self.y)))
        
        # 灰色边框
        pygame.draw.rect(screen, GRAY, (int(self.x), int(self.y), self.width, self.height), 2)
    
    def check_collision(self, ball):
        """检测与球的碰撞
        
        Args:
            ball: Ball对象
            
        Returns:
            bool: 是否发生有效碰撞（通过冷却时间检查）
        """
        import pygame
        
        # v4.0.5修复：检查碰撞冷却时间，防止球在挡板和墙壁之间反复反弹导致分数暴涨
        current_time = pygame.time.get_ticks()
        ball_id = id(ball)  # 使用球的id作为唯一标识
        
        # 如果该球还在冷却时间内，跳过碰撞检测
        if ball_id in self.collision_cooldowns:
            if current_time < self.collision_cooldowns[ball_id]:
                return False
            else:
                # 冷却时间已过，删除记录
                del self.collision_cooldowns[ball_id]
        
        # 简单的矩形-圆形碰撞检测
        closest_x = max(self.x, min(ball.x, self.x + self.width))
        closest_y = max(self.y, min(ball.y, self.y + self.height))
        
        distance_x = ball.x - closest_x
        distance_y = ball.y - closest_y
        distance = math.sqrt(distance_x ** 2 + distance_y ** 2)
        
        if distance < ball.radius:
            # 发生碰撞，设置冷却时间（300毫秒）
            self.collision_cooldowns[ball_id] = current_time + 300
            
            # 反弹球
            if abs(distance_x) > abs(distance_y):
                ball.dx = -ball.dx
            else:
                ball.dy = -ball.dy
            
            # 分离重叠
            overlap = ball.radius - distance
            if distance > 0:
                ball.x += (distance_x / distance) * overlap
                ball.y += (distance_y / distance) * overlap
            
            return True
        return False
