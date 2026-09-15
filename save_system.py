"""
弹球游戏 v3.1.1 - 存档系统模块
管理玩家进度、成就、主题等数据的保存和加载
"""

import json
import os
from datetime import datetime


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
            "version": "4.0",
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
            },
            # v4.0新增：商店系统数据
            "shop": {
                "coins": 0,
                "purchases": {}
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
    
    # v4.0新增：商店系统方法
    def get_coins(self):
        """获取金币数量"""
        return self.data.get("shop", {}).get("coins", 0)
    
    def set_coins(self, coins):
        """设置金币数量"""
        if "shop" not in self.data:
            self.data["shop"] = {"coins": 0, "purchases": {}}
        self.data["shop"]["coins"] = coins
    
    def get_shop_purchases(self):
        """获取已购买的商品列表"""
        return self.data.get("shop", {}).get("purchases", {})
    
    def purchase_shop_item(self, item_id):
        """记录商品购买"""
        if "shop" not in self.data:
            self.data["shop"] = {"coins": 0, "purchases": {}}
        self.data["shop"]["purchases"][item_id] = True
    
    def reset_shop_purchases(self):
        """重置商店购买记录（仅用于测试）"""
        if "shop" in self.data:
            self.data["shop"]["purchases"] = {}
