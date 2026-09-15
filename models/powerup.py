"""
弹球游戏 v4.0 - PowerUp类模块
定义道具系统（v4.0扩展版，9种道具）
"""

import pygame
import random
from constants import *


class PowerUp:
    """道具类 - v4.0扩展版"""
    
    POWERUP_TYPES = {
        # 常见道具
        'freeze': {
            'name': '时间冻结',
            'icon': '❄️',
            'color': CYAN,
            'duration': 5000,  # 5秒
            'description': '暂停扣分5秒',
            'rarity': 'common'
        },
        'double_score': {
            'name': '积分加倍',
            'icon': '💰',
            'color': GOLD,
            'duration': 30000,  # 30秒
            'description': '接下来10次碰撞得分×2',
            'rarity': 'common'
        },
        'shield': {
            'name': '保护罩',
            'icon': '🛡️',
            'color': GREEN,
            'duration': 10000,  # 10秒
            'description': '10秒内不会因低分删球',
            'rarity': 'common'
        },
        
        # 普通道具
        'speed_boost': {
            'name': '速度爆发',
            'icon': '⚡',
            'color': YELLOW,
            'duration': 8000,  # 8秒
            'description': '所有球速度×1.5',
            'rarity': 'uncommon'
        },
        'magnet': {
            'name': '强力磁铁',
            'icon': '🧲',
            'color': MAGENTA,
            'duration': 12000,  # 12秒
            'description': '所有球相互吸引',
            'rarity': 'uncommon'
        },
        
        # 稀有道具
        'super_bomb': {
            'name': '超级炸弹',
            'icon': '💣',
            'color': RED,
            'duration': 0,  # 即时效果
            'description': '立即清除最慢的3个球，每个+50分',
            'rarity': 'rare'
        },
        
        # 史诗道具
        'rainbow_rain': {
            'name': '彩虹雨',
            'icon': '🌈',
            'color': (255, 100, 255),
            'duration': 0,  # 永久效果（直到使用）
            'description': '接下来5个生成的球免费且必为彩虹球',
            'rarity': 'epic'
        },
        'time_rewind': {
            'name': '时间倒流',
            'icon': '⏰',
            'color': PURPLE,
            'duration': 0,  # 即时效果
            'description': '恢复最近删除的2个球',
            'rarity': 'epic'
        },
        
        # 传说道具
        'precision_strike': {
            'name': '精准打击',
            'icon': '🎯',
            'color': ORANGE,
            'duration': 0,  # 下次碰撞生效
            'description': '下一个碰撞得分×5',
            'rarity': 'legendary'
        }
    }
    
    # 掉落概率权重（根据稀有度）
    DROP_WEIGHTS = {
        'common': 50,      # 常见：50%
        'uncommon': 25,    # 普通：25%
        'rare': 15,        # 稀有：15%
        'epic': 8,         # 史诗：8%
        'legendary': 2     # 传说：2%
    }
    
    def __init__(self, x, y, powerup_type=None):
        self.x = x
        self.y = y
        self.radius = 15
        
        # 随机选择道具类型（根据稀有度权重）
        if powerup_type is None:
            powerup_type = self._random_powerup_by_rarity()
        
        self.powerup_type = powerup_type
        type_info = self.POWERUP_TYPES[powerup_type]
        
        self.color = type_info['color']
        self.icon = type_info['icon']
        self.duration = type_info['duration']
        self.rarity = type_info['rarity']
        self.description = type_info['description']
        
        # 缓慢下落
        self.dy = 1
        self.dx = random.uniform(-0.5, 0.5)
        
        # 存在时间8秒
        self.lifetime = 8000
        self.max_lifetime = 8000
        
        # 闪烁效果
        self.blink_timer = 0
    
    def _random_powerup_by_rarity(self):
        """根据稀有度权重随机选择道具类型"""
        # 按稀有度分组
        rarity_groups = {}
        for ptype, info in self.POWERUP_TYPES.items():
            rarity = info['rarity']
            if rarity not in rarity_groups:
                rarity_groups[rarity] = []
            rarity_groups[rarity].append(ptype)
        
        # 根据权重选择稀有度
        rarities = list(rarity_groups.keys())
        weights = [self.DROP_WEIGHTS[r] for r in rarities]
        chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]
        
        # 从选中的稀有度中随机选择一个道具
        return random.choice(rarity_groups[chosen_rarity])
    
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
        # 外圈发光效果（根据稀有度）
        glow_colors = {
            'common': WHITE,
            'uncommon': CYAN,
            'rare': GOLD,
            'epic': MAGENTA,
            'legendary': ORANGE
        }
        glow_color = glow_colors.get(self.rarity, WHITE)
        
        if (self.blink_timer // 10) % 2 == 0:
            pygame.draw.circle(screen, glow_color, (int(self.x), int(self.y)), self.radius + 4)
        
        # 道具本体
        pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), self.radius)
        pygame.draw.circle(screen, BLACK, (int(self.x), int(self.y)), self.radius, 2)
        
        # 显示图标（用首字母代替）
        font = pygame.font.Font(None, 20)
        icon_map = {
            '❄️': 'F', '💰': 'D', '🛡️': 'S',
            '⚡': 'V', '🧲': 'M', '💣': 'B',
            '🌈': 'R', '⏰': 'T', '🎯': 'P'
        }
        icon_text = icon_map.get(self.icon, '?')
        text = font.render(icon_text, True, WHITE)
        text_rect = text.get_rect(center=(int(self.x), int(self.y)))
        screen.blit(text, text_rect)
    
    def get_remaining_time(self):
        """获取剩余时间（秒）"""
        return max(0, int(self.lifetime / 1000))
