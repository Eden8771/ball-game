"""
弹球游戏 v3.2 - Particle和FloatingText类模块
定义粒子特效和浮动文字
"""

import pygame
import random
import math
from constants import *


class Particle:
    """粒子特效类"""
    
    def __init__(self, x, y, color, velocity=None, lifetime=30, size=3):
        self.x = x
        self.y = y
        self.color = color
        self.size = size
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        
        # 如果没有指定速度，随机生成
        if velocity is None:
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1, 4)
            self.dx = speed * math.cos(angle)
            self.dy = speed * math.sin(angle)
        else:
            self.dx, self.dy = velocity
        
        self.alpha = 255  # 透明度
    
    def update(self):
        """更新粒子状态"""
        self.x += self.dx
        self.y += self.dy
        self.lifetime -= 1
        
        # 计算透明度
        self.alpha = int(255 * (self.lifetime / self.max_lifetime))
        
        # 重力效果
        self.dy += 0.1
        
        return self.lifetime > 0
    
    def draw(self, screen):
        """绘制粒子"""
        if self.alpha > 0:
            # 创建临时surface以支持透明度
            particle_surface = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
            alpha_color = (*self.color, self.alpha)
            pygame.draw.circle(particle_surface, alpha_color, (self.size, self.size), self.size)
            screen.blit(particle_surface, (int(self.x - self.size), int(self.y - self.size)))


class FloatingText:
    """浮动文字类（用于显示得分）"""
    
    def __init__(self, x, y, text, color=GOLD, size=24):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.size = size
        self.lifetime = 40
        self.max_lifetime = 40
        self.dy = -2  # 向上移动
    
    def update(self):
        """更新浮动文字"""
        self.y += self.dy
        self.lifetime -= 1
        return self.lifetime > 0
    
    def draw(self, screen):
        """绘制浮动文字"""
        if self.lifetime > 0:
            alpha = int(255 * (self.lifetime / self.max_lifetime))
            font = load_chinese_font(self.size)
            
            # 创建带透明度的文本
            text_surface = font.render(self.text, True, self.color)
            
            # 缩放效果
            scale = 1.0 + (1 - self.lifetime / self.max_lifetime) * 0.5
            scaled_size = int(self.size * scale)
            scaled_font = load_chinese_font(scaled_size)
            scaled_surface = scaled_font.render(self.text, True, self.color)
            
            text_rect = scaled_surface.get_rect(center=(int(self.x), int(self.y)))
            screen.blit(scaled_surface, text_rect)
