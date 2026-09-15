"""
弹球游戏 v3.3 - 主题系统模块
管理游戏视觉主题（扩展版，4个主题）
"""

import pygame
import random
from constants import *


class ThemeSystem:
    """主题系统 - 管理游戏视觉主题"""
    
    def __init__(self, save_system):
        self.save_system = save_system
        # v3.3扩展：定义4个主题
        self.themes = {
            'classic': {
                'name': '经典主题',
                'background': WHITE,
                'text_color': BLACK,
                'accent_color': BLUE,
                'unlocked': True,
                'unlock_condition': None,
                'description': '简洁清爽的经典风格'
            },
            'starry': {
                'name': '星空主题',
                'background': (0, 0, 50),
                'text_color': WHITE,
                'accent_color': GOLD,
                'unlocked': False,
                'unlock_condition': 3,  # 通关第3关解锁
                'description': '深邃的星空背景，闪烁的星星'
            },
            'neon': {
                'name': '霓虹主题',
                'background': (10, 0, 20),
                'text_color': MAGENTA,
                'accent_color': CYAN,
                'unlocked': False,
                'unlock_condition': 6,  # 通关第6关解锁
                'description': '赛博朋克风格的霓虹光效'
            },
            'nature': {
                'name': '自然主题',
                'background': (34, 139, 34),
                'text_color': WHITE,
                'accent_color': YELLOW,
                'unlocked': False,
                'unlock_condition': 9,  # 通关第9关解锁
                'description': '清新的自然绿色调'
            }
        }
        
        # 从存档加载主题状态
        saved_themes = save_system.get_themes()
        for theme_data in saved_themes:
            theme_id = theme_data['id']
            if theme_id in self.themes:
                self.themes[theme_id]['unlocked'] = theme_data['unlocked']
        
        self.current_theme = save_system.get_current_theme()
        self.stars = [(random.randint(0, WINDOW_WIDTH), 
                      random.randint(0, WINDOW_HEIGHT),
                      random.randint(1, 3)) for _ in range(80)]
        self.neon_lines = [(random.randint(0, WINDOW_WIDTH), 
                           random.randint(0, WINDOW_HEIGHT),
                           random.choice([0, 1])) for _ in range(20)]  # (x, y, direction)
    
    def apply_background(self, screen):
        """应用主题背景"""
        theme = self.themes[self.current_theme]
        
        if self.current_theme == 'starry':
            # 星空主题：绘制渐变背景和星星
            for y in range(WINDOW_HEIGHT):
                color_ratio = y / WINDOW_HEIGHT
                b = int(50 + color_ratio * 50)
                pygame.draw.line(screen, (0, 0, b), (0, y), (WINDOW_WIDTH, y))
            
            # 闪烁星星
            for x, y, size in self.stars:
                brightness = random.randint(150, 255)
                pygame.draw.circle(screen, (brightness, brightness, brightness), (x, y), size)
        
        elif self.current_theme == 'neon':
            # 霓虹主题：深色背景+网格线
            screen.fill(theme['background'])
            
            # 绘制霓虹网格
            for x in range(0, WINDOW_WIDTH, 40):
                alpha = random.randint(100, 200)
                pygame.draw.line(screen, (*CYAN, alpha), (x, 0), (x, WINDOW_HEIGHT), 1)
            for y in range(0, WINDOW_HEIGHT, 40):
                alpha = random.randint(100, 200)
                pygame.draw.line(screen, (*MAGENTA, alpha), (0, y), (WINDOW_WIDTH, y), 1)
        
        elif self.current_theme == 'nature':
            # 自然主题：渐变绿色背景
            for y in range(WINDOW_HEIGHT):
                color_ratio = y / WINDOW_HEIGHT
                g = int(100 + color_ratio * 80)
                pygame.draw.line(screen, (20, g, 20), (0, y), (WINDOW_WIDTH, y))
        
        else:
            # 经典主题：纯色背景
            screen.fill(theme['background'])
    
    def get_text_color(self):
        """获取文字颜色"""
        return self.themes[self.current_theme]['text_color']
    
    def get_accent_color(self):
        """获取强调色"""
        return self.themes[self.current_theme]['accent_color']
    
    def check_unlocks(self, current_level):
        """检查是否有新主题解锁"""
        newly_unlocked = []
        for theme_id, theme in self.themes.items():
            if theme['unlock_condition'] and current_level >= theme['unlock_condition']:
                if not theme['unlocked']:
                    theme['unlocked'] = True
                    self.save_system.unlock_theme(theme_id)
                    newly_unlocked.append(theme)
        return newly_unlocked
    
    def switch_theme(self, theme_id):
        """切换主题"""
        if theme_id in self.themes and self.themes[theme_id]['unlocked']:
            self.current_theme = theme_id
            self.save_system.set_current_theme(theme_id)
            return True
        return False
    
    def get_unlocked_themes(self):
        """获取已解锁主题列表"""
        return {tid: t for tid, t in self.themes.items() if t['unlocked']}
    
    def get_all_themes(self):
        """获取所有主题列表（用于UI显示）"""
        return self.themes
