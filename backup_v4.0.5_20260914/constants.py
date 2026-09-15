"""
弹球游戏 v3.2 - 常量定义模块
包含所有游戏常量、颜色定义和配置参数
"""

import pygame
import os

# 初始化pygame（仅用于字体）
pygame.init()

# 游戏常量
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60

# 颜色定义
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)
GRAY = (128, 128, 128)
LIGHT_BLUE = (173, 216, 230)
DARK_GRAY = (64, 64, 64)
GOLD = (255, 215, 0)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)  # v3.1新增：霓虹主题用
BROWN = (139, 69, 19)    # v3.1新增：自然主题用

# 加载字体
def load_chinese_font(size):
    """加载中文字体"""
    # 尝试常见的中文字体路径
    font_paths = [
        'C:/Windows/Fonts/simhei.ttf',      # 黑体
        'C:/Windows/Fonts/simsun.ttc',      # 宋体
        'C:/Windows/Fonts/msyh.ttc',        # 微软雅黑
        'C:/Windows/Fonts/msyh.ttf',
        'C:/Windows/Fonts/simkai.ttf',      # 楷体
        'C:/Windows/Fonts/hpsimplifiedhans-regular.ttf',  # HP Simplified Hans
    ]
    
    for font_path in font_paths:
        if os.path.exists(font_path):
            try:
                return pygame.font.Font(font_path, size)
            except:
                continue
    
    # 如果都找不到，使用系统默认字体
    return pygame.font.Font(None, size)
