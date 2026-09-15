import pygame
import sys
import random
import math
import os
import json  # v3.1新增：用于存档系统
from datetime import datetime  # v3.1新增：用于时间戳

# 初始化pygame
pygame.init()
pygame.mixer.init()  # 初始化混音器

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

# v3.1新增：存档系统
class SaveSystem:
    """游戏存档系统 - 管理玩家进度、成就、主题等数据"""
    
    SAVE_FILE = "save_data.json"
    
    def __init__(self):
        self.data = self.load_save_data()
        if not self.data:
            self.data = self.create_default_save()
    
    def create_default_save(self):
        """创建默认存档"""
        return {
            "version": "3.1",
            "last_save_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "player_progress": {
                "highest_level": 1,
                "total_play_time": 0,
                "games_played": 0,
                "games_won": 0
            },
            "achievements": {},
            "themes": [
                {"id": "classic", "unlocked": True},
                {"id": "starry", "unlocked": False}
            ],
            "current_theme": "classic",
            "statistics": {
                "total_score": 0,
                "highest_score": 0,
                "max_combo": 0,
                "total_balls_placed": 0,
                "total_collisions": 0,
                "total_powerups_collected": 0,
                "total_bomb_kills": 0
            }
        }
    
    def load_save_data(self):
        """加载存档数据"""
        if os.path.exists(self.SAVE_FILE):
            try:
                with open(self.SAVE_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"加载存档失败: {e}")
                return None
        return None
    
    def save_game(self, game_stats):
        """保存游戏进度
        
        Args:
            game_stats: 字典，包含游戏统计数据
        """
        # 更新玩家进度
        if 'current_level' in game_stats:
            current_highest = self.data["player_progress"]["highest_level"]
            self.data["player_progress"]["highest_level"] = max(
                current_highest, 
                game_stats['current_level']
            )
        
        if 'session_time' in game_stats:
            self.data["player_progress"]["total_play_time"] += game_stats['session_time']
        
        if 'game_won' in game_stats and game_stats['game_won']:
            self.data["player_progress"]["games_played"] += 1
            self.data["player_progress"]["games_won"] += 1
        elif 'game_played' in game_stats:
            self.data["player_progress"]["games_played"] += 1
        
        # 更新统计数据
        stats = self.data["statistics"]
        if 'final_score' in game_stats:
            stats["total_score"] += game_stats['final_score']
            stats["highest_score"] = max(stats["highest_score"], game_stats['final_score'])
        
        if 'max_combo' in game_stats:
            stats["max_combo"] = max(stats["max_combo"], game_stats['max_combo'])
        
        if 'balls_placed' in game_stats:
            stats["total_balls_placed"] += game_stats['balls_placed']
        
        if 'collisions' in game_stats:
            stats["total_collisions"] += game_stats['collisions']
        
        if 'powerups_collected' in game_stats:
            stats["total_powerups_collected"] += game_stats['powerups_collected']
        
        if 'bomb_kills' in game_stats:
            stats["total_bomb_kills"] += game_stats['bomb_kills']
        
        # 更新成就
        if 'achievements' in game_stats:
            for ach_id, ach_data in game_stats['achievements'].items():
                self.data["achievements"][ach_id] = ach_data
        
        # 更新时间戳
        self.data["last_save_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 写入文件
        try:
            with open(self.SAVE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存失败: {e}")
            return False
    
    def reset_save(self):
        """重置存档"""
        self.data = self.create_default_save()
        try:
            with open(self.SAVE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"重置失败: {e}")
            return False
    
    def get_highest_level(self):
        """获取最高关卡"""
        return self.data["player_progress"]["highest_level"]
    
    def get_statistics(self):
        """获取统计数据"""
        return self.data["statistics"]
    
    def get_achievements(self):
        """获取成就数据"""
        return self.data["achievements"]
    
    def unlock_achievement(self, achievement_id, progress=1, reward=0):
        """解锁成就"""
        if achievement_id not in self.data["achievements"]:
            self.data["achievements"][achievement_id] = {
                "unlocked": True,
                "progress": progress,
                "unlock_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "reward": reward
            }
            return True
        return False
    
    def get_themes(self):
        """获取主题数据"""
        return self.data["themes"]
    
    def get_current_theme(self):
        """获取当前主题"""
        return self.data["current_theme"]
    
    def set_current_theme(self, theme_id):
        """设置当前主题"""
        self.data["current_theme"] = theme_id
    
    def unlock_theme(self, theme_id):
        """解锁主题"""
        for theme in self.data["themes"]:
            if theme["id"] == theme_id:
                theme["unlocked"] = True
                return True
        return False
    
    def is_theme_unlocked(self, theme_id):
        """检查主题是否已解锁"""
        for theme in self.data["themes"]:
            if theme["id"] == theme_id:
                return theme["unlocked"]
        return False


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


# v3.1新增：成就系统（简化版）
class AchievementSystem:
    """成就系统 - 追踪和解锁成就"""
    
    def __init__(self, save_system):
        self.save_system = save_system
        # 定义5个基础成就
        self.achievements = {
            'A01': {'name': '初出茅庐', 'icon': '🎯', 'condition': 'level_1', 'target': 1, 'reward': 0, 'unlocked': False},
            'A02': {'name': '连击新手', 'icon': '🔥', 'condition': 'combo_5', 'target': 5, 'reward': 200, 'unlocked': False},
            'A03': {'name': '球海战术', 'icon': '⚡', 'condition': 'balls_15', 'target': 15, 'reward': 500, 'unlocked': False},
            'A04': {'name': '财富自由', 'icon': '💰', 'condition': 'score_30000', 'target': 30000, 'reward': 1000, 'unlocked': False},
            'A05': {'name': '关卡达人', 'icon': '🏆', 'condition': 'level_5', 'target': 5, 'reward': 0, 'unlocked': False},
        }
        
        # 从存档加载已解锁状态
        saved_achievements = save_system.get_achievements()
        for ach_id, ach_data in saved_achievements.items():
            if ach_id in self.achievements:
                self.achievements[ach_id]['unlocked'] = ach_data.get('unlocked', False)
        
        self.max_combo = 0
        self.max_balls = 0
    
    def update(self, level, score, combo, balls_count):
        """更新成就进度"""
        self.max_combo = max(self.max_combo, combo)
        self.max_balls = max(self.max_balls, balls_count)
        
        newly_unlocked = []
        
        # 检查每个成就
        for ach_id, ach in self.achievements.items():
            if ach['unlocked']:
                continue
            
            unlocked = False
            progress = 0
            
            if ach['condition'] == 'level_1' and level >= 1:
                unlocked = True
                progress = 1
            elif ach['condition'] == 'combo_5' and self.max_combo >= 5:
                unlocked = True
                progress = self.max_combo
            elif ach['condition'] == 'balls_15' and self.max_balls >= 15:
                unlocked = True
                progress = self.max_balls
            elif ach['condition'] == 'score_30000' and score >= 30000:
                unlocked = True
                progress = score
            elif ach['condition'] == 'level_5' and level >= 5:
                unlocked = True
                progress = level
            
            if unlocked:
                ach['unlocked'] = True
                self.save_system.unlock_achievement(ach_id, progress, ach['reward'])
                newly_unlocked.append(ach)
        
        return newly_unlocked
    
    def get_completion_rate(self):
        """获取完成度"""
        unlocked = sum(1 for a in self.achievements.values() if a['unlocked'])
        return unlocked / len(self.achievements) * 100


# v3.1新增：主题系统（简化版）
class ThemeSystem:
    """主题系统 - 管理游戏视觉主题"""
    
    def __init__(self, save_system):
        self.save_system = save_system
        self.themes = {
            'classic': {
                'name': '经典主题',
                'background': WHITE,
                'text_color': BLACK,
                'accent_color': BLUE,
                'unlocked': True,
                'unlock_condition': None
            },
            'starry': {
                'name': '星空主题',
                'background': (0, 0, 50),
                'text_color': WHITE,
                'accent_color': GOLD,
                'unlocked': False,
                'unlock_condition': 3  # 通关第3关解锁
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


# v3.1新增：移动障碍物系统（简化版 - 仅移动挡板）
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
        """检测与球的碰撞"""
        # 简单的矩形-圆形碰撞检测
        closest_x = max(self.x, min(ball.x, self.x + self.width))
        closest_y = max(self.y, min(ball.y, self.y + self.height))
        
        distance_x = ball.x - closest_x
        distance_y = ball.y - closest_y
        distance = math.sqrt(distance_x ** 2 + distance_y ** 2)
        
        if distance < ball.radius:
            # 发生碰撞，反弹球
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


class PowerUp:
    """道具类"""
    
    POWERUP_TYPES = {
        'freeze': {
            'name': '时间冻结',
            'icon': '❄️',
            'color': CYAN,
            'duration': 5000,  # 5秒
            'description': '暂停扣分5秒'
        },
        'double_score': {
            'name': '积分加倍',
            'icon': '💰',
            'color': GOLD,
            'duration': 30000,  # 30秒
            'description': '接下来10次碰撞得分×2'
        },
        'shield': {
            'name': '保护罩',
            'icon': '🛡️',
            'color': GREEN,
            'duration': 10000,  # 10秒
            'description': '10秒内不会因低分删球'
        }
    }
    
    def __init__(self, x, y, powerup_type=None):
        self.x = x
        self.y = y
        self.radius = 15
        
        # 随机选择道具类型
        if powerup_type is None:
            powerup_type = random.choice(list(self.POWERUP_TYPES.keys()))
        
        self.powerup_type = powerup_type
        type_info = self.POWERUP_TYPES[powerup_type]
        
        self.color = type_info['color']
        self.icon = type_info['icon']
        self.duration = type_info['duration']
        
        # 缓慢下落
        self.dy = 1
        self.dx = random.uniform(-0.5, 0.5)
        
        # v3.0调整：存在时间从10秒降至8秒 (-20%)
        self.lifetime = 8000  # v2.0: 10000 → v3.0: 8000
        self.max_lifetime = 8000
        
        # 闪烁效果
        self.blink_timer = 0
    
    def update(self, dt):
        """更新道具状态"""
        self.x += self.dx
        self.y += self.dy
        self.lifetime -= dt
        self.blink_timer += 1
        
        # 边界反弹
        if self.x - self.radius <= 0 or self.x + self.radius >= WINDOW_WIDTH:
            self.dx = -self.dx
        if self.y - self.radius <= 0 or self.y + self.radius >= WINDOW_HEIGHT:
            self.dy = -self.dy
        
        return self.lifetime > 0
    
    def draw(self, screen):
        """绘制道具"""
        # 外圈闪烁效果
        if (self.blink_timer // 10) % 2 == 0:
            pygame.draw.circle(screen, WHITE, (int(self.x), int(self.y)), self.radius + 3)
        
        # 道具本体
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(screen, BLACK, (int(self.x), int(self.y)), self.radius, 2)
        
        # 显示图标（用首字母代替）
        font = pygame.font.Font(None, 20)
        icon_map = {'❄️': 'F', '💰': 'D', '🛡️': 'S'}
        icon_text = icon_map.get(self.icon, '?')
        text = font.render(icon_text, True, WHITE)
        text_rect = text.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(text, text_rect)
    
    def get_remaining_time(self):
        """获取剩余时间（秒）"""
        return max(0, int(self.lifetime / 1000))


def check_ball_collision(ball1, ball2):
    """检测两个球之间的碰撞并处理反弹，返回是否发生碰撞"""
    dx = ball2.x - ball1.x
    dy = ball2.y - ball1.y
    distance = math.sqrt(dx ** 2 + dy ** 2)
    
    # 如果两球距离小于半径之和，说明发生碰撞
    if distance < ball1.radius + ball2.radius:
        # 计算碰撞后的新速度（弹性碰撞）
        # 法线方向
        nx = dx / distance
        ny = dy / distance
        
        # 切线方向
        tx = -ny
        ty = nx
        
        # 分解速度到法线和切线方向
        v1n = ball1.dx * nx + ball1.dy * ny
        v1t = ball1.dx * tx + ball1.dy * ty
        v2n = ball2.dx * nx + ball2.dy * ny
        v2t = ball2.dx * tx + ball2.dy * ty
        
        # 交换法线方向的速度（假设质量相等）
        v1n_new = v2n
        v2n_new = v1n
        
        # 重新组合速度
        ball1.dx = v1n_new * nx + v1t * tx
        ball1.dy = v1n_new * ny + v1t * ty
        ball2.dx = v2n_new * nx + v2t * tx
        ball2.dy = v2n_new * ny + v2t * ty
        
        # 分离重叠的球
        overlap = (ball1.radius + ball2.radius - distance) / 2
        ball1.x -= overlap * nx
        ball1.y -= overlap * ny
        ball2.x += overlap * nx
        ball2.y += overlap * ny
        
        return True
    
    return False


def show_help_screen(screen):
    """显示帮助屏幕（支持平滑滚动）"""
    font_title = load_chinese_font(48)
    font_heading = load_chinese_font(28)
    font_body = load_chinese_font(22)
    font_small = load_chinese_font(20)
    
    # 帮助内容（v3.0更新）
    help_content = [
        ("🎯 游戏目标", "在积分耗尽前达到目标分数，进入下一关"),
        ("🖱️ 基本操作", "点击鼠标左键在游戏区域生成弹球"),
        ("💰 得分规则", "球撞击墙壁：+4~18分  |  球之间相撞：+15~45分"),
        ("⚽ 球的类型", "普通球(60%)、重球(15%)、轻球(15%)"),
        ("", "炸弹球(5%)、磁铁球(3%)、彩虹球(2%)"),
        ("⚡ 特殊球效果", "H-重球:撞墙+18分 | L-轻球:速度快"),
        ("", "B-炸弹球:碰撞爆炸清球(+35分/球) | M-磁铁球:吸引其他球"),
        ("", "R-彩虹球:每次碰撞变色，得分×1.5"),
        ("🔥 连击系统", "2秒内连续碰撞获得倍率加成"),
        ("", "3连击1.1倍 | 5连击1.3倍 | 8连击1.6倍 | 12连击2.0倍"),
        ("🎁 道具系统", "碰撞有概率掉落道具，拾取获得增益"),
        ("", "❄️时间冻结:暂停扣分5秒"),
        ("", "💰积分加倍:接下来10次碰撞×1.5得分"),
        ("", "🛡️保护罩:10秒内不因低分删球"),
        ("⚽ 放置球机制", "前3个球免费（v3.0调整）"),
        ("", "第4-11个球：120分/个"),
        ("", "第12-19个球：270分/个"),
        ("", "每8个付费球价格增加150分"),
        ("⏱️ 时间惩罚", "每秒扣除30分（仅在有球在场时）"),
        ("📈 难度递增", "每2分钟，每秒扣分值增加40分"),
        (" 失败条件", "积分不足时随机删除球，所有球消失则失败"),
        ("✨ 通关条件", "达到目标分数即可通关"),
        ("", "第1关：15000分（v3.0调整）"),
        ("", "每关目标分数递增25000分"),
        ("⌨️ 快捷键", "H键：打开/关闭帮助"),
        ("", "R键：重新开始游戏"),
        ("", "N键：进入下一关（通关后）"),
        ("", "ESC键：关闭帮助"),
    ]
    
    # 滚动相关
    scroll_offset = 0  # 滚动偏移量（像素）
    scroll_speed = 3  # 每次滚动的像素数（平滑滚动）
    
    # 定义内容区域
    content_area_y = 80  # 内容区域顶部
    content_area_height = WINDOW_HEIGHT - 180  # 内容区域高度（留出底部按钮空间）
    content_padding_bottom = 50  # 底部内边距，防止最后一行被截断
    
    # 预计算每行内容的高度
    line_heights = []
    for heading, content in help_content:
        if heading:
            line_heights.append(40)  # 标题行高
        if content:
            line_heights.append(32)  # 内容行高
        else:
            line_heights.append(10)  # 空行高
    
    # 计算内容总高度（加上底部内边距）
    content_total_height = sum(line_heights) + content_padding_bottom
    
    # 计算最大滚动距离
    max_scroll = max(0, content_total_height - content_area_height)
    
    waiting = True
    
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_h or event.key == pygame.K_ESCAPE:
                    return
                # 键盘滚动（平滑）
                if event.key == pygame.K_UP or event.key == pygame.K_w:
                    scroll_offset = max(0, scroll_offset - 20)
                if event.key == pygame.K_DOWN or event.key == pygame.K_s:
                    scroll_offset = min(max_scroll, scroll_offset + 20)
            
            # 鼠标滚轮滚动（平滑）
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 4:  # 滚轮向上
                    scroll_offset = max(0, scroll_offset - 30)
                elif event.button == 5:  # 滚轮向下
                    scroll_offset = min(max_scroll, scroll_offset + 30)
                elif event.button == 1:  # 左键点击
                    mouse_x, mouse_y = event.pos
                    # 关闭按钮
                    close_rect = pygame.Rect(WINDOW_WIDTH // 2 - 60, WINDOW_HEIGHT - 60, 120, 40)
                    if close_rect.collidepoint(mouse_x, mouse_y):
                        return
            
            # 鼠标拖拽滚动（修正方向）
            if event.type == pygame.MOUSEMOTION and event.buttons[0]:  # 按住左键拖动
                # event.rel[1] 是垂直方向的移动距离，向下为正值
                # 向下拖动时应该增加scroll_offset（向下滚动）
                scroll_offset = max(0, min(max_scroll, scroll_offset + event.rel[1]))
        
        # 绘制帮助界面背景
        screen.fill(LIGHT_BLUE)
        
        # 标题（固定在顶部）
        title_text = font_title.render(" 游戏帮助", True, BLACK)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, 40))
        screen.blit(title_text, title_rect)
        
        # 绘制分割线
        pygame.draw.line(screen, BLACK, (80, 65), (WINDOW_WIDTH - 80, 65), 2)
        
        # 绘制内容区域背景（白色背景）
        content_bg_rect = pygame.Rect(60, content_area_y, WINDOW_WIDTH - 80, content_area_height)
        pygame.draw.rect(screen, WHITE, content_bg_rect)
        pygame.draw.rect(screen, BLACK, content_bg_rect, 2)  # 边框
        
        # 设置裁剪区域，确保内容不溢出白色框
        clip_rect = pygame.Rect(62, content_area_y + 2, WINDOW_WIDTH - 84, content_area_height - 4)
        old_clip = screen.get_clip()
        screen.set_clip(clip_rect)
        
        # 绘制滚动内容
        y_offset = content_area_y + 20 - scroll_offset
        
        for i, (heading, content) in enumerate(help_content):
            # 计算当前行的显示位置
            current_y = y_offset
            
            if heading:
                # 检查是否在可见区域内
                if current_y >= content_area_y - 50 and current_y <= content_area_y + content_area_height + 50:
                    heading_text = font_heading.render(heading, True, BLUE)
                    screen.blit(heading_text, (80, current_y))
                y_offset += 40
            
            if content:
                current_y = y_offset
                # 检查是否在可见区域内
                if current_y >= content_area_y - 50 and current_y <= content_area_y + content_area_height + 50:
                    content_text = font_body.render(content, True, BLACK)
                    screen.blit(content_text, (100, current_y))
                y_offset += 32
            else:
                y_offset += 10
        
        # 恢复裁剪区域
        screen.set_clip(old_clip)
        
        # 绘制滚动条（右侧）
        if max_scroll > 0:
            scrollbar_width = 10
            scrollbar_x = WINDOW_WIDTH - 25
            scrollbar_y = content_area_y
            
            # 滚动条背景
            pygame.draw.rect(screen, GRAY, (scrollbar_x, scrollbar_y, scrollbar_width, content_area_height))
            
            # 滚动条滑块高度（根据可见区域比例计算）
            slider_height = max(40, content_area_height * (content_area_height / content_total_height))
            
            # 滑块位置
            if max_scroll > 0:
                slider_y = scrollbar_y + (scroll_offset / max_scroll) * (content_area_height - slider_height)
            else:
                slider_y = scrollbar_y
            
            # 绘制滑块
            pygame.draw.rect(screen, BLUE, (scrollbar_x, int(slider_y), scrollbar_width, int(slider_height)))
        
        # 关闭按钮（固定在底部）
        close_text = font_small.render("关闭 (H/Esc)", True, WHITE)
        close_rect = pygame.Rect(WINDOW_WIDTH // 2 - 60, WINDOW_HEIGHT - 60, 120, 40)
        pygame.draw.rect(screen, RED, close_rect)
        close_text_rect = close_text.get_rect(center=close_rect.center)
        screen.blit(close_text, close_text_rect)
        
        # 滚动提示
        if max_scroll > 0:
            hint_text = font_small.render("↑↓ 或滚轮滚动 | 拖拽滚动条", True, BLACK)
            hint_rect = hint_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 90))
            screen.blit(hint_text, hint_rect)
        
        pygame.display.flip()


def show_message_screen(screen, title, message, sub_message=None):
    """显示消息屏幕（失败或通关）"""
    font_large = load_chinese_font(72)
    font_medium = load_chinese_font(36)
    font_small = load_chinese_font(24)
    
    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:  # R键重新开始
                    return "restart"
                elif event.key == pygame.K_n and sub_message:  # N键下一关
                    return "next_level"
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # 检查是否点击了按钮
                    mouse_x, mouse_y = event.pos
                    
                    # 重新开始按钮
                    restart_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 50, 200, 50)
                    if restart_rect.collidepoint(mouse_x, mouse_y):
                        return "restart"
                    
                    # 下一关按钮（如果有）
                    if sub_message:
                        next_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 120, 200, 50)
                        if next_rect.collidepoint(mouse_x, mouse_y):
                            return "next_level"
        
        screen.fill(WHITE)
        
        # 显示标题
        title_text = font_large.render(title, True, BLACK)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 100))
        screen.blit(title_text, title_rect)
        
        # 显示消息
        message_text = font_medium.render(message, True, BLACK)
        message_rect = message_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 30))
        screen.blit(message_text, message_rect)
        
        # 显示重新开始按钮
        restart_button_font = font_small
        restart_text = restart_button_font.render("重新开始 (R)", True, WHITE)
        restart_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 50, 200, 50)
        pygame.draw.rect(screen, GREEN, restart_rect)
        restart_text_rect = restart_text.get_rect(center=restart_rect.center)
        screen.blit(restart_text, restart_text_rect)
        
        # 显示下一关按钮（如果有）
        if sub_message:
            next_text = restart_button_font.render("下一关 (N)", True, WHITE)
            next_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 120, 200, 50)
            pygame.draw.rect(screen, BLUE, next_rect)
            next_text_rect = next_text.get_rect(center=next_rect.center)
            screen.blit(next_text, next_text_rect)
        
        pygame.display.flip()


def main(level=1):
    """主函数"""
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption(f"弹球游戏 - 第{level}关")
    clock = pygame.time.Clock()
    
    # v3.1新增：初始化存档系统
    save_system = SaveSystem()
    
    # v3.1新增：初始化成就系统
    achievement_system = AchievementSystem(save_system)
    
    # v3.1新增：初始化主题系统
    theme_system = ThemeSystem(save_system)
    
    # v3.1新增：生成障碍物（根据关卡）
    obstacles = []
    if level >= 2:
        # 第2关开始有移动挡板
        obstacle_count = min(2, (level - 1) // 2)
        for _ in range(obstacle_count):
            direction = random.choice(['horizontal', 'vertical'])
            x = random.randint(100, WINDOW_WIDTH - 150)
            y = random.randint(100, WINDOW_HEIGHT - 150)
            speed = random.uniform(2, 4)
            obstacles.append(MovingObstacle(x, y, direction, speed))
    
    balls = []
    score = 400  # v2.0: 500 → v3.0: 400 (-20%) 初始积分为400
    balls_placed = 0  # 已放置的球数量
    free_balls = 3  # v2.0: 5 → v3.0: 3 (-40%) 免费球数量减少
    paid_balls = 0  # 已付费的球数量
    
    # v3.1新增：游戏统计数据
    session_start_time = pygame.time.get_ticks()
    max_combo_achieved = 0
    max_balls_achieved = 0
    total_collisions = 0
    total_powerups_collected = 0
    total_bomb_kills = 0
    
    # 计时器用于每秒扣分
    last_time = pygame.time.get_ticks()
    second_counter = 0
    game_time_counter = 0  # 游戏总时间计时器（毫秒）- 用于2分钟周期判断
    total_game_time = 0  # 累计总游戏时间（毫秒）- 用于显示
    base_penalty = 30  # v2.0: 20 → v3.0: 30 (+50%) 基础每秒扣分值提高
    current_penalty = 30  # v2.0: 20 → v3.0: 30 (+50%) 当前每秒扣分值
    has_earned_points = False  # 标记是否曾经获得过分数（通过碰撞）
    
    # 新增：连击系统
    combo_counter = 0
    combo_multiplier = 1.0
    last_collision_time = 0
    combo_timeout = 2000  # 2秒连击超时
    
    # 新增：特效系统
    particles = []  # 粒子列表
    floating_texts = []  # 浮动文字列表
    
    # 新增：道具系统
    powerups = []  # 道具列表
    active_powerups = {}  # 激活的道具 {type: end_time}
    collision_count_since_double = 0  # 双倍得分期间的碰撞计数
    
    # 帮助按钮位置
    help_button_rect = pygame.Rect(WINDOW_WIDTH - 100, 10, 80, 30)
    
    running = True
    while running:
        # 计算时间差
        current_time = pygame.time.get_ticks()
        dt = current_time - last_time
        last_time = current_time
        
        # 累计秒数
        second_counter += dt
        game_time_counter += dt
        total_game_time += dt  # 累计总游戏时间
        
        # v3.0调整：每2分钟（120秒）增加40分的每秒扣分（原每3分钟+20分）
        if game_time_counter >= 120000:  # 120秒 = 120000毫秒
            current_penalty += 40  # v2.0: +20 → v3.0: +40 (+100%)
            game_time_counter = 0  # 重置计时器（只重置周期计时器，不影响总时间）
        
        # 检查时间冻结道具
        time_frozen = 'freeze' in active_powerups and current_time < active_powerups['freeze']
        
        # 每秒扣除当前扣分值（只有在有球的时候才扣分，且未被冻结）
        if second_counter >= 1000 and balls and not time_frozen:
            score -= current_penalty
            second_counter = 0
        
        # 清理过期的激活道具
        expired_powerups = [ptype for ptype, end_time in active_powerups.items() if current_time >= end_time]
        for ptype in expired_powerups:
            del active_powerups[ptype]
        
        # 处理事件
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            # 检查帮助按钮点击
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if help_button_rect.collidepoint(event.pos):
                    show_help_screen(screen)
            
            # 键盘快捷键
            if event.type == pygame.KEYDOWN and event.key == pygame.K_h:
                show_help_screen(screen)
            
            # 鼠标点击事件
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # 左键点击
                    x, y = event.pos
                    
                    # 检查是否点击了帮助按钮
                    if help_button_rect.collidepoint(x, y):
                        show_help_screen(screen)
                        continue
                    
                    # 检查是否在有效区域点击（避免点击UI区域生成球）
                    if y > 50 and y < WINDOW_HEIGHT - 50:
                        # 如果还没有放置任何球，第一个球免费且不扣分
                        if balls_placed == 0:
                            new_ball = Ball(x, y)
                            balls.append(new_ball)
                            balls_placed += 1
                        # 前5个球免费（从第2个到第5个）
                        elif balls_placed < free_balls:
                            new_ball = Ball(x, y)
                            balls.append(new_ball)
                            balls_placed += 1
                        else:
                            # v3.0调整：计算当前球的价格（提高基础价格和增长速度）
                            ball_price = 120 + (paid_balls // 8) * 150  # v2.0: 100 + (//10) * 100
                            
                            # 检查是否有彩虹雨道具
                            rainbow_rain_active = 'rainbow_rain' in active_powerups
                            if rainbow_rain_active and active_powerups['rainbow_rain'] > 0:
                                # 免费生成彩虹球
                                new_ball = Ball(x, y, 'rainbow')
                                balls.append(new_ball)
                                balls_placed += 1
                                active_powerups['rainbow_rain'] -= 1
                                if active_powerups['rainbow_rain'] <= 0:
                                    del active_powerups['rainbow_rain']
                            elif score >= ball_price:
                                new_ball = Ball(x, y)
                                balls.append(new_ball)
                                balls_placed += 1
                                paid_balls += 1
                                score -= ball_price
                            else:
                                # 积分不足，随机删除一个球
                                if balls:
                                    removed_index = random.randint(0, len(balls) - 1)
                                    balls.pop(removed_index)
        
        # 更新所有球的位置
        for ball in balls[:]:  # 使用切片复制列表，避免在迭代时修改
            ball.move()
            wall_collision = ball.check_wall_collision()
            if wall_collision:
                wall_score = ball.get_wall_score()
                
                # 应用双倍得分道具
                if 'double_score' in active_powerups:
                    wall_score *= 2
                
                score += wall_score
                has_earned_points = True
                
                # 添加碰撞粒子
                for _ in range(5):
                    particles.append(Particle(ball.x, ball.y, ball.color))
                
                # 添加得分飘字
                floating_texts.append(FloatingText(ball.x, ball.y, f"+{wall_score}"))
        
        # 检测球与球之间的碰撞
        collisions_this_frame = []
        for i in range(len(balls)):
            for j in range(i + 1, len(balls)):
                if check_ball_collision(balls[i], balls[j]):
                    collisions_this_frame.append((i, j))
        
        # 处理碰撞
        for i, j in collisions_this_frame:
            ball1 = balls[i]
            ball2 = balls[j]
            
            # 计算得分
            collision_score = ball1.get_collision_score() + ball2.get_collision_score()
            
            # 应用双倍得分道具（v3.0调整：×2 → ×1.5）
            if 'double_score' in active_powerups:
                collision_score = int(collision_score * 1.5)  # v2.0: ×2 → v3.0: ×1.5 (-25%)
                collision_count_since_double += 1
                
                # 检查双倍得分是否用完
                if collision_count_since_double >= 10:
                    del active_powerups['double_score']
                    collision_count_since_double = 0
            
            score += collision_score
            has_earned_points = True
            
            # 连击系统
            time_since_last_collision = current_time - last_collision_time
            if time_since_last_collision < combo_timeout:
                combo_counter += 1
            else:
                combo_counter = 1
            
            last_collision_time = current_time
            
            # 计算连击倍率（v3.0平衡调整）
            if combo_counter >= 12:
                combo_multiplier = 2.0   # v2.0: 3.0 → v3.0: 2.0 (-33%)
            elif combo_counter >= 8:
                combo_multiplier = 1.6   # v2.0: 2.0 → v3.0: 1.6 (-20%)
            elif combo_counter >= 5:
                combo_multiplier = 1.3   # v2.0: 1.5 → v3.0: 1.3 (-13%)
            elif combo_counter >= 3:
                combo_multiplier = 1.1   # v2.0: 1.2 → v3.0: 1.1 (-8%)
            else:
                combo_multiplier = 1.0
            
            # 应用连击倍率
            score = int(score * combo_multiplier) if combo_multiplier > 1.0 else score
            
            # 添加碰撞粒子
            mid_x = (ball1.x + ball2.x) / 2
            mid_y = (ball1.y + ball2.y) / 2
            for _ in range(10):
                particles.append(Particle(mid_x, mid_y, ball1.color))
                particles.append(Particle(mid_x, mid_y, ball2.color))
            
            # 添加得分飘字
            display_score = int(collision_score * combo_multiplier)
            floating_texts.append(FloatingText(mid_x, mid_y, f"+{display_score}", 
                                             color=GOLD if combo_multiplier > 1.0 else WHITE))
            
            # 炸弹球爆炸效果
            if ball1.special == 'bomb' or ball2.special == 'bomb':
                # 找到炸弹球
                bomb_ball = ball1 if ball1.special == 'bomb' else ball2
                other_ball = ball2 if ball1.special == 'bomb' else ball1
                
                # 爆炸粒子效果
                for _ in range(30):
                    particles.append(Particle(bomb_ball.x, bomb_ball.y, RED, size=5))
                
                # 清除周围最近的3个球（不包括自己）
                balls_to_remove = []
                for k, other in enumerate(balls):
                    if other != bomb_ball and other != other_ball:
                        dist = math.sqrt((other.x - bomb_ball.x)**2 + (other.y - bomb_ball.y)**2)
                        if dist < 150:  # 爆炸范围
                            balls_to_remove.append((k, dist))
                
                # 按距离排序，清除最近的3个
                balls_to_remove.sort(key=lambda x: x[1])
                for k, _ in balls_to_remove[:3]:
                    if k < len(balls):
                        # 添加消除粒子
                        eliminated_ball = balls[k]
                        for _ in range(8):
                            particles.append(Particle(eliminated_ball.x, eliminated_ball.y, eliminated_ball.color))
                        balls.pop(k)
                        score += 35  # v2.0: +50 → v3.0: +35 (-30%)
                        floating_texts.append(FloatingText(eliminated_ball.x, eliminated_ball.y, "+35", color=RED))
                
                # 移除炸弹球
                if bomb_ball in balls:
                    balls.remove(bomb_ball)
                
                # v3.0调整：掉落道具概率从80%降至60%
                if random.random() < 0.6:  # v2.0: 0.8 → v3.0: 0.6 (-25%)
                    powerups.append(PowerUp(bomb_ball.x, bomb_ball.y))
            
            # 磁铁球效果
            if ball1.special == 'magnet' or ball2.special == 'magnet':
                magnet_ball = ball1 if ball1.special == 'magnet' else ball2
                
                # 吸引附近的球
                for other in balls:
                    if other != magnet_ball:
                        dist = math.sqrt((other.x - magnet_ball.x)**2 + (other.y - magnet_ball.y)**2)
                        if dist < 200 and dist > 0:  # 磁力范围
                            # 计算吸引力方向
                            dx = (magnet_ball.x - other.x) / dist
                            dy = (magnet_ball.y - other.y) / dist
                            force = 0.3  # 磁力强度
                            other.dx += dx * force
                            other.dy += dy * force
            
            # 随机掉落道具（v3.0调整：降低掉落率）
            # v2.0: 每50次碰撞20%概率 (0.004)
            # v3.0: 每50次碰撞15%概率 (0.003)
            if random.random() < 0.003:  # 约每50次碰撞15%概率
                powerups.append(PowerUp(random.randint(50, WINDOW_WIDTH-50), 
                                       random.randint(50, WINDOW_HEIGHT-50)))
        
        # v3.1新增：更新障碍物
        for obstacle in obstacles:
            obstacle.update()
            # 检测障碍物与球的碰撞
            for ball in balls[:]:
                if obstacle.check_collision(ball):
                    score += 12  # 障碍物碰撞得分
                    total_collisions += 1
                    # 添加少量粒子
                    for _ in range(5):
                        particles.append(Particle(ball.x, ball.y, WHITE))
        
        # v3.1新增：更新统计数据
        max_combo_achieved = max(max_combo_achieved, combo_counter)
        max_balls_achieved = max(max_balls_achieved, len(balls))
        
        # v3.1新增：检查成就解锁
        newly_unlocked = achievement_system.update(level, score, combo_counter, len(balls))
        
        # v3.1新增：检查主题解锁
        theme_system.check_unlocks(level)
        
        # 更新粒子
        particles = [p for p in particles if p.update()]
        
        # 更新浮动文字
        floating_texts = [ft for ft in floating_texts if ft.update()]
        
        # 更新道具
        powerups = [p for p in powerups if p.update(dt)]
        
        # 检测球与道具的碰撞
        for ball in balls[:]:
            for powerup in powerups[:]:
                dist = math.sqrt((ball.x - powerup.x)**2 + (ball.y - powerup.y)**2)
                if dist < ball.radius + powerup.radius:
                    # 拾取道具
                    powerup_type = powerup.powerup_type
                    
                    if powerup_type == 'freeze':
                        active_powerups['freeze'] = current_time + powerup.duration
                    elif powerup_type == 'double_score':
                        active_powerups['double_score'] = current_time + powerup.duration
                        collision_count_since_double = 0
                    elif powerup_type == 'shield':
                        active_powerups['shield'] = current_time + powerup.duration
                    
                    # 移除道具
                    powerups.remove(powerup)
                    
                    # 添加拾取特效
                    for _ in range(15):
                        particles.append(Particle(powerup.x, powerup.y, powerup.color, size=4))
                    
                    # 显示拾取提示
                    floating_texts.append(FloatingText(powerup.x, powerup.y, 
                                                      PowerUp.POWERUP_TYPES[powerup_type]['name'],
                                                      color=powerup.color, size=28))
                    break
        
        # 检查积分是否不足100分且有球存在（只有在曾经获得过分数后才检查）
        shield_active = 'shield' in active_powerups
        if has_earned_points and score < 100 and balls and not shield_active:
            # 随机删除一个球
            removed_index = random.randint(0, len(balls) - 1)
            removed_ball = balls.pop(removed_index)
            # 添加删除粒子
            for _ in range(8):
                particles.append(Particle(removed_ball.x, removed_ball.y, removed_ball.color))
        
        # 检查游戏状态
        if not balls and balls_placed > 0:
            # v3.1新增：保存游戏数据（失败）
            session_time = (pygame.time.get_ticks() - session_start_time) / 1000  # 转换为秒
            save_system.save_game({
                'current_level': level,
                'session_time': session_time,
                'game_played': True,
                'final_score': score,
                'max_combo': max_combo_achieved,
                'balls_placed': balls_placed,
                'collisions': total_collisions,
                'powerups_collected': total_powerups_collected,
                'bomb_kills': total_bomb_kills,
                'achievements': achievement_system.achievements
            })
            
            # 没有球了，显示失败界面
            result = show_message_screen(screen, "游戏失败", "所有球都已消失！")
            if result == "restart":
                # 重新开始当前关卡
                main(level)
                return
        
        # 检查是否通关（v3.0调整：提高目标分数）
        # v2.0: target_score = level * 10000
        # v3.0: target_score = 15000 + (level-1) * 25000
        target_score = 15000 + (level - 1) * 25000
        if score >= target_score:
            # v3.1新增：保存游戏数据（通关）
            session_time = (pygame.time.get_ticks() - session_start_time) / 1000  # 转换为秒
            save_system.save_game({
                'current_level': level,
                'session_time': session_time,
                'game_won': True,
                'final_score': score,
                'max_combo': max_combo_achieved,
                'balls_placed': balls_placed,
                'collisions': total_collisions,
                'powerups_collected': total_powerups_collected,
                'bomb_kills': total_bomb_kills,
                'achievements': achievement_system.achievements
            })
            
            result = show_message_screen(screen, "恭喜通关！", f"已达到目标分数: {target_score}", 
                                        sub_message="下一关")
            if result == "restart":
                # 重新开始当前关卡
                main(level)
                return
            elif result == "next_level":
                # 进入下一关
                main(level + 1)
                return
        
        # 绘制（v3.1修改：使用主题背景）
        theme_system.apply_background(screen)
        
        # v3.1新增：绘制障碍物
        for obstacle in obstacles:
            obstacle.draw(screen)
        
        # 绘制所有球
        for ball in balls:
            ball.draw(screen)
        
        # 绘制道具
        for powerup in powerups:
            powerup.draw(screen)
        
        # 绘制粒子
        for particle in particles:
            particle.draw(screen)
        
        # 绘制浮动文字
        for ft in floating_texts:
            ft.draw(screen)
        
        # 显示UI信息
        font = load_chinese_font(36)
        small_font = load_chinese_font(24)
        
        # 绘制帮助按钮
        pygame.draw.rect(screen, LIGHT_BLUE, help_button_rect, 2)
        help_text = small_font.render("帮助(H)", True, BLUE)
        help_text_rect = help_text.get_rect(center=help_button_rect.center)
        screen.blit(help_text, help_text_rect)
        
        # 显示分数（带颜色变化）
        score_color = GREEN if score > 500 else (RED if score < 200 else BLACK)
        score_text = font.render(f"积分: {score}", True, score_color)
        screen.blit(score_text, (10, 10))
        
        # 显示目标分数
        target_text = small_font.render(f"目标: {target_score}", True, BLACK)
        screen.blit(target_text, (10, 50))
        
        # 显示关卡
        level_text = small_font.render(f"第 {level} 关", True, BLACK)
        screen.blit(level_text, (10, 80))
        
        # 显示球的数量
        ball_count_text = small_font.render(f"球的数量: {len(balls)}", True, BLACK)
        screen.blit(ball_count_text, (10, 110))
        
        # 显示游戏时间（分钟:秒）
        total_seconds = int(total_game_time / 1000)
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        time_text = small_font.render(f"游戏时间: {minutes:02d}:{seconds:02d}", True, BLACK)
        screen.blit(time_text, (10, 140))
        
        # 显示每秒扣分值
        penalty_color = RED if not time_frozen else GRAY
        penalty_status = "冻结" if time_frozen else str(current_penalty)
        penalty_text = small_font.render(f"每秒扣分: {penalty_status}", True, penalty_color)
        screen.blit(penalty_text, (10, 170))
        
        # 显示当前球价格或免费球信息
        if balls_placed < free_balls:
            free_text = small_font.render(f"免费球剩余: {free_balls - balls_placed}", True, GREEN)
            screen.blit(free_text, (10, 200))
        else:
            # 计算当前球价格
            current_ball_price = 100 + (paid_balls // 10) * 100
            price_text = small_font.render(f"当前球价格: {current_ball_price}分", True, ORANGE)
            screen.blit(price_text, (10, 200))
            
            # 显示已付费球数量
            paid_text = small_font.render(f"已付费球: {paid_balls}", True, BLACK)
            screen.blit(paid_text, (10, 230))
        
        # 显示连击信息
        if combo_counter >= 3:
            combo_color = GOLD if combo_multiplier >= 2.0 else ORANGE
            combo_text = small_font.render(f"连击: {combo_counter}x ({combo_multiplier}倍)", True, combo_color)
            screen.blit(combo_text, (WINDOW_WIDTH - 250, 10))
        
        # 显示激活的道具状态
        powerup_y = 40
        for ptype, end_time in active_powerups.items():
            remaining = max(0, int((end_time - current_time) / 1000))
            powerup_info = PowerUp.POWERUP_TYPES.get(ptype)
            if powerup_info:
                status_text = small_font.render(f"{powerup_info['icon']} {powerup_info['name']}: {remaining}秒", 
                                               True, powerup_info['color'])
                screen.blit(status_text, (WINDOW_WIDTH - 250, powerup_y))
                powerup_y += 30
        
        # 显示提示信息
        hint = small_font.render("点击空白处生成弹球", True, BLACK)
        screen.blit(hint, (10, WINDOW_HEIGHT - 30))
        
        pygame.display.flip()
        clock.tick(FPS)
    
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
