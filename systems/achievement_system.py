"""
弹球游戏 v3.3 - 成就系统模块
追踪和解锁玩家成就（扩展版，15个成就）
"""


class AchievementSystem:
    """成就系统 - 追踪和解锁成就"""
    
    def __init__(self, save_system):
        self.save_system = save_system
        # v3.3扩展：定义15个成就
        self.achievements = {
            # 基础成就（5个）
            'A01': {'name': '初出茅庐', 'icon': '🎯', 'condition': 'level_1', 'target': 1, 'reward': 0, 'unlocked': False, 'description': '完成第1关'},
            'A02': {'name': '连击新手', 'icon': '🔥', 'condition': 'combo_5', 'target': 5, 'reward': 200, 'unlocked': False, 'description': '达到5连击'},
            'A03': {'name': '球海战术', 'icon': '⚡', 'condition': 'balls_15', 'target': 15, 'reward': 500, 'unlocked': False, 'description': '场上同时有15个球'},
            'A04': {'name': '财富自由', 'icon': '💰', 'condition': 'score_30000', 'target': 30000, 'reward': 1000, 'unlocked': False, 'description': '单局积分超过30000'},
            'A05': {'name': '关卡达人', 'icon': '🏆', 'condition': 'level_5', 'target': 5, 'reward': 0, 'unlocked': False, 'description': '通关第5关'},
            
            # 进阶成就（5个）
            'A06': {'name': '连击大师', 'icon': '🌟', 'condition': 'combo_10', 'target': 10, 'reward': 500, 'unlocked': False, 'description': '达到10连击'},
            'A07': {'name': '超级球海', 'icon': '💫', 'condition': 'balls_25', 'target': 25, 'reward': 1000, 'unlocked': False, 'description': '场上同时有25个球'},
            'A08': {'name': '百万富翁', 'icon': '💎', 'condition': 'score_100000', 'target': 100000, 'reward': 2000, 'unlocked': False, 'description': '单局积分超过100000'},
            'A09': {'name': '关卡专家', 'icon': '👑', 'condition': 'level_10', 'target': 10, 'reward': 0, 'unlocked': False, 'description': '通关第10关'},
            'A10': {'name': '道具收集者', 'icon': '🎁', 'condition': 'powerups_20', 'target': 20, 'reward': 300, 'unlocked': False, 'description': '单局收集20个道具'},
            
            # 高级成就（5个）
            'A11': {'name': '连击之神', 'icon': '⚡', 'condition': 'combo_15', 'target': 15, 'reward': 1000, 'unlocked': False, 'description': '达到15连击'},
            'A12': {'name': '终极球海', 'icon': '🌊', 'condition': 'balls_40', 'target': 40, 'reward': 2000, 'unlocked': False, 'description': '场上同时有40个球'},
            'A13': {'name': '亿万富翁', 'icon': '🏅', 'condition': 'score_500000', 'target': 500000, 'reward': 5000, 'unlocked': False, 'description': '单局积分超过500000'},
            'A14': {'name': '传奇玩家', 'icon': '🎖️', 'condition': 'level_20', 'target': 20, 'reward': 0, 'unlocked': False, 'description': '通关第20关'},
            'A15': {'name': '完美主义者', 'icon': '✨', 'condition': 'no_ball_lost', 'target': 1, 'reward': 3000, 'unlocked': False, 'description': '通关且未损失任何球'},
        }
        
        # 从存档加载已解锁状态
        saved_achievements = save_system.get_achievements()
        for ach_id, ach_data in saved_achievements.items():
            if ach_id in self.achievements:
                self.achievements[ach_id]['unlocked'] = ach_data.get('unlocked', False)
        
        self.max_combo = 0
        self.max_balls = 0
        self.total_powerups = 0
        self.balls_lost = 0
    
    def update(self, level, score, combo, balls_count, powerups_collected=0, ball_lost=False):
        """更新成就进度
        
        Args:
            level: 当前关卡
            score: 当前分数
            combo: 当前连击数
            balls_count: 当前球数量
            powerups_collected: 本局收集的道具数
            ball_lost: 是否损失了球
        """
        self.max_combo = max(self.max_combo, combo)
        self.max_balls = max(self.max_balls, balls_count)
        self.total_powerups += powerups_collected
        if ball_lost:
            self.balls_lost += 1
        
        newly_unlocked = []
        
        # 检查每个成就
        for ach_id, ach in self.achievements.items():
            if ach['unlocked']:
                continue
            
            unlocked = False
            progress = 0
            
            # 基础成就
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
            
            # 进阶成就
            elif ach['condition'] == 'combo_10' and self.max_combo >= 10:
                unlocked = True
                progress = self.max_combo
            elif ach['condition'] == 'balls_25' and self.max_balls >= 25:
                unlocked = True
                progress = self.max_balls
            elif ach['condition'] == 'score_100000' and score >= 100000:
                unlocked = True
                progress = score
            elif ach['condition'] == 'level_10' and level >= 10:
                unlocked = True
                progress = level
            elif ach['condition'] == 'powerups_20' and self.total_powerups >= 20:
                unlocked = True
                progress = self.total_powerups
            
            # 高级成就
            elif ach['condition'] == 'combo_15' and self.max_combo >= 15:
                unlocked = True
                progress = self.max_combo
            elif ach['condition'] == 'balls_40' and self.max_balls >= 40:
                unlocked = True
                progress = self.max_balls
            elif ach['condition'] == 'score_500000' and score >= 500000:
                unlocked = True
                progress = score
            elif ach['condition'] == 'level_20' and level >= 20:
                unlocked = True
                progress = level
            elif ach['condition'] == 'no_ball_lost' and level >= 1 and self.balls_lost == 0:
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
    
    def get_achievement_list(self):
        """获取成就列表（用于UI显示）"""
        return self.achievements
