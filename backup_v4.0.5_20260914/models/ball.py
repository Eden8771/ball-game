"""
弹球游戏 v3.2 - Ball类模块
定义各种类型的球及其行为
"""

import pygame
import random
import math
from constants import *


class Ball:
    """球类"""
    
    # 球类型定义（v3.0平衡调整）
    BALL_TYPES = {
        'normal': {
            'name': '普通球',
            'color_range': [RED, BLUE, GREEN, YELLOW, ORANGE, PURPLE],
            'radius_range': (15, 30),
            'speed_range': (3, 6),
            'wall_score': 8,      # v2.0: 10 → v3.0: 8 (-20%)
            'collision_score': 20, # v2.0: 30 → v3.0: 20 (-33%)
            'probability': 0.60
        },
        'heavy': {
            'name': '重球',
            'color': DARK_GRAY,
            'radius_range': (25, 35),
            'speed_range': (2, 4),
            'wall_score': 18,      # v2.0: 25 → v3.0: 18 (-28%)
            'collision_score': 30, # v2.0: 45 → v3.0: 30 (-33%)
            'probability': 0.15
        },
        'light': {
            'name': '轻球',
            'color': LIGHT_BLUE,
            'radius_range': (12, 20),
            'speed_range': (5, 8),
            'wall_score': 4,       # v2.0: 5 → v3.0: 4 (-20%)
            'collision_score': 15, # v2.0: 20 → v3.0: 15 (-25%)
            'probability': 0.15
        },
        'bomb': {
            'name': '炸弹球',
            'color': RED,
            'radius_range': (20, 28),
            'speed_range': (3, 5),
            'wall_score': 12,      # v2.0: 15 → v3.0: 12 (-20%)
            'collision_score': 35, # v2.0: 50 → v3.0: 35 (-30%)
            'probability': 0.05,
            'special': 'explode'
        },
        'magnet': {
            'name': '磁铁球',
            'color': PURPLE,
            'radius_range': (18, 25),
            'speed_range': (3, 5),
            'wall_score': 10,      # v2.0: 12 → v3.0: 10 (-17%)
            'collision_score': 25, # v2.0: 35 → v3.0: 25 (-29%)
            'probability': 0.03,
            'special': 'magnet'
        },
        'rainbow': {
            'name': '彩虹球',
            'colors': [RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE],
            'radius_range': (18, 28),
            'speed_range': (4, 6),
            'wall_score': 15,      # v2.0: 20 → v3.0: 15 (-25%)
            'collision_score': 45, # v2.0: 60 → v3.0: 45 (-25%)
            'probability': 0.02,
            'special': 'rainbow'
        }
    }
    
    def __init__(self, x, y, ball_type=None):
        self.x = x
        self.y = y
        
        # 如果没有指定类型，根据概率随机选择
        if ball_type is None:
            ball_type = self._select_ball_type()
        
        self.ball_type = ball_type
        type_info = self.BALL_TYPES[ball_type]
        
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
        self.blink_timer = 0  # 用于炸弹球闪烁
    
    def _select_ball_type(self):
        """根据概率选择球类型"""
        rand = random.random()
        cumulative_prob = 0
        
        for ball_type, info in self.BALL_TYPES.items():
            cumulative_prob += info['probability']
            if rand <= cumulative_prob:
                return ball_type
        
        return 'normal'  # 默认返回普通球
    
    def move(self):
        """移动球"""
        self.x += self.dx
        self.y += self.dy
        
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
    
    def check_wall_collision(self):
        """检测与墙壁的碰撞并反弹"""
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
        
        return collided
    
    def get_wall_score(self):
        """获取撞墙得分"""
        return self.BALL_TYPES[self.ball_type]['wall_score']
    
    def get_collision_score(self):
        """获取碰撞得分"""
        return self.BALL_TYPES[self.ball_type]['collision_score']
    
    def draw(self, screen):
        """绘制球"""
        # 绘制球体
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.radius)
        
        # 绘制边框
        border_color = BLACK
        if self.special == 'bomb':
            # 炸弹球闪烁效果
            if (self.blink_timer // 5) % 2 == 0:
                border_color = YELLOW
        elif self.special == 'magnet':
            # 磁铁球光晕效果
            pygame.draw.circle(screen, PURPLE, (int(self.x), int(self.y)), self.radius + 3, 2)
        elif self.special == 'rainbow':
            # 彩虹球金色边框
            border_color = GOLD
        
        pygame.draw.circle(screen, border_color, (int(self.x), int(self.y)), self.radius, 2)
        
        # 绘制球类型标识（小字母）
        font = pygame.font.Font(None, 16)
        type_labels = {
            'normal': '',
            'heavy': 'H',
            'light': 'L',
            'bomb': 'B',
            'magnet': 'M',
            'rainbow': 'R'
        }
        label = type_labels.get(self.ball_type, '')
        if label:
            text = font.render(label, True, WHITE)
            text_rect = text.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(text, text_rect)
