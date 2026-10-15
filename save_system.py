"""
弹球游戏 v5.0 - 存档系统模块

管理玩家进度、成就、主题、商店、设置、排行榜等数据的保存和加载。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- T1.8 修复 B17：存档改用**绝对路径**，不再取决于启动时的工作目录。
  同时区分 PyInstaller 打包环境（sys.frozen），避免 exe 模式下存档
  被写入 _MEIPASS 临时目录而在退出后丢失（对应 T5.5 高风险项）。
- T5.1 新增 settings 字段（音量 / 震动 / 粒子密度 / 拖尾 / FPS 显示）
- T4.4 新增 leaderboards 字段（4 模式 Top 10）
- T4.5 扩充 statistics（分球种计数、总时长、通关率）
- 全面向后兼容 v4.0 存档：所有读取均走 .get(key, default)，缺失字段自动补齐，
  不强制玩家重置存档。
"""

import json
import os
import sys
from datetime import datetime

from constants import LEADERBOARD_TOP_N


def get_base_dir():
    """获取可写的基准目录

    - 开发环境：项目根目录（本文件所在目录）
    - PyInstaller 打包环境：exe 所在目录
      （绝不能用 __file__ 或 sys._MEIPASS，那是只读临时解压目录，退出即丢失）
    """
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def get_save_path():
    """获取存档文件绝对路径"""
    return os.path.join(get_base_dir(), 'save_data.json')


class SaveSystem:
    """游戏存档系统"""

    SAVE_VERSION = "5.0"

    # 默认设置（T5.1）
    DEFAULT_SETTINGS = {
        'audio_enabled': True,
        'audio_volume': 0.6,
        'screen_shake': True,
        'particle_density': 'high',     # low / medium / high
        'ball_trail': True,
        'show_fps': False,
    }

    def __init__(self, save_path=None):
        # 修复 B17：使用绝对路径
        self.SAVE_FILE = save_path or get_save_path()
        self.data = self.load_save_data()
        if not self.data:
            self.data = self.create_default_save()
        else:
            self._migrate()

    # ------------------------------------------------------------------
    # 默认结构与迁移
    # ------------------------------------------------------------------
    def create_default_save(self):
        """创建默认存档"""
        return {
            "version": self.SAVE_VERSION,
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
                {"id": "starry", "unlocked": False},
                {"id": "neon", "unlocked": False},
                {"id": "nature", "unlocked": False}
            ],
            "current_theme": "classic",
            "statistics": {
                "total_score": 0,
                "highest_score": 0,
                "max_combo": 0,
                "total_balls_placed": 0,
                "total_collisions": 0,
                "total_powerups_collected": 0,
                "total_bomb_kills": 0,
                # v5.0 新增
                "total_balls_lost": 0,
                "total_obstacle_hits": 0,
                "highest_single_score": 0,
                "ball_type_counts": {},
                "endless_best_time_ms": 0,
                "timed_best_score": 0,
            },
            "shop": {
                "coins": 0,
                "purchases": {}
            },
            # v5.0 新增
            "settings": dict(self.DEFAULT_SETTINGS),
            "leaderboards": {mode: [] for mode in
                             ('level', 'endless', 'timed', 'zen')},
        }

    def _migrate(self):
        """补齐旧存档缺失的字段（向后兼容 v3.x / v4.0，不强制重置）"""
        default = self.create_default_save()

        for key, value in default.items():
            if key not in self.data:
                self.data[key] = value

        # 逐层补齐嵌套字典
        for section in ('player_progress', 'statistics', 'shop', 'settings'):
            if not isinstance(self.data.get(section), dict):
                self.data[section] = dict(default[section])
                continue
            for k, v in default[section].items():
                self.data[section].setdefault(k, v)

        # 设置项类型校正（防止旧值类型错误导致崩溃）
        settings = self.data['settings']
        for k, v in self.DEFAULT_SETTINGS.items():
            if not isinstance(settings.get(k), type(v)):
                settings[k] = v
        if settings.get('particle_density') not in ('low', 'medium', 'high'):
            settings['particle_density'] = 'high'

        # 排行榜结构校正
        boards = self.data.get('leaderboards')
        if not isinstance(boards, dict):
            boards = {}
        for mode in ('level', 'endless', 'timed', 'zen'):
            if not isinstance(boards.get(mode), list):
                boards[mode] = []
            # 只保留合法条目并截断到 Top N
            boards[mode] = [e for e in boards[mode] if isinstance(e, dict)][:LEADERBOARD_TOP_N]
        self.data['leaderboards'] = boards

        # 主题列表补齐（v4.0 存档可能只有 2 个主题）
        existing_ids = {t.get('id') for t in self.data['themes'] if isinstance(t, dict)}
        for theme in default['themes']:
            if theme['id'] not in existing_ids:
                self.data['themes'].append(dict(theme))

        self.data['version'] = self.SAVE_VERSION

    # ------------------------------------------------------------------
    # 读写
    # ------------------------------------------------------------------
    def load_save_data(self):
        """加载存档数据"""
        try:
            if os.path.exists(self.SAVE_FILE):
                with open(self.SAVE_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"加载存档失败: {e}")
        return None

    def _write(self):
        """写入存档文件"""
        try:
            self.data["last_save_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(self.SAVE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存失败: {e}")
            return False

    def save_game(self, game_stats):
        """保存游戏进度

        Args:
            game_stats: 字典，包含游戏统计数据
        """
        progress = self.data["player_progress"]

        if 'current_level' in game_stats:
            progress["highest_level"] = max(progress["highest_level"],
                                            game_stats['current_level'])

        if 'session_time' in game_stats:
            progress["total_play_time"] += game_stats['session_time']

        if 'game_won' in game_stats and game_stats['game_won']:
            progress["games_played"] += 1
            progress["games_won"] += 1
        elif 'game_played' in game_stats:
            progress["games_played"] += 1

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

        # v5.0 新增统计
        if 'balls_lost' in game_stats:
            stats["total_balls_lost"] += game_stats['balls_lost']
        if 'obstacle_hits' in game_stats:
            stats["total_obstacle_hits"] += game_stats['obstacle_hits']
        if 'highest_single_score' in game_stats:
            stats["highest_single_score"] = max(stats["highest_single_score"],
                                                game_stats['highest_single_score'])
        if 'ball_type_counts' in game_stats:
            counts = stats.setdefault("ball_type_counts", {})
            for bt, n in game_stats['ball_type_counts'].items():
                counts[bt] = counts.get(bt, 0) + int(n)
        if 'endless_time_ms' in game_stats:
            stats["endless_best_time_ms"] = max(stats["endless_best_time_ms"],
                                                game_stats['endless_time_ms'])
        if 'timed_score' in game_stats:
            stats["timed_best_score"] = max(stats["timed_best_score"],
                                            game_stats['timed_score'])

        # 更新成就
        if 'achievements' in game_stats:
            for ach_id, ach_data in game_stats['achievements'].items():
                self.data["achievements"][ach_id] = ach_data

        return self._write()

    def reset_save(self):
        """重置存档"""
        self.data = self.create_default_save()
        return self._write()

    # ------------------------------------------------------------------
    # 进度与统计
    # ------------------------------------------------------------------
    def get_highest_level(self):
        return self.data["player_progress"]["highest_level"]

    def get_player_progress(self):
        return self.data["player_progress"]

    def get_statistics(self):
        return self.data["statistics"]

    def get_clear_rate(self):
        """通关率（%）"""
        p = self.data["player_progress"]
        played = p.get("games_played", 0)
        if played <= 0:
            return 0.0
        return round(p.get("games_won", 0) / played * 100.0, 1)

    def get_total_play_time_formatted(self):
        """总游戏时长（时:分:秒）"""
        total = int(self.data["player_progress"].get("total_play_time", 0))
        h, rem = divmod(total, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h}小时{m}分"
        if m:
            return f"{m}分{s}秒"
        return f"{s}秒"

    # ------------------------------------------------------------------
    # 成就
    # ------------------------------------------------------------------
    def get_achievements(self):
        return self.data["achievements"]

    def unlock_achievement(self, achievement_id, progress=1, reward=0):
        """解锁成就（已解锁则返回 False，避免重复发放奖励）"""
        if achievement_id not in self.data["achievements"]:
            self.data["achievements"][achievement_id] = {
                "unlocked": True,
                "progress": progress,
                "unlock_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "reward": reward
            }
            return True
        return False

    # ------------------------------------------------------------------
    # 主题
    # ------------------------------------------------------------------
    def get_themes(self):
        return self.data["themes"]

    def get_current_theme(self):
        return self.data["current_theme"]

    def set_current_theme(self, theme_id):
        self.data["current_theme"] = theme_id

    def unlock_theme(self, theme_id):
        for theme in self.data["themes"]:
            if theme["id"] == theme_id:
                if theme["unlocked"]:
                    return False
                theme["unlocked"] = True
                return True
        return False

    def unlock_all_themes(self):
        """商店「解锁全部主题」升级效果（T1.4）"""
        changed = False
        for theme in self.data["themes"]:
            if not theme.get("unlocked"):
                theme["unlocked"] = True
                changed = True
        return changed

    def is_theme_unlocked(self, theme_id):
        for theme in self.data["themes"]:
            if theme["id"] == theme_id:
                return theme.get("unlocked", False)
        return False

    # ------------------------------------------------------------------
    # 商店
    # ------------------------------------------------------------------
    def get_coins(self):
        return self.data.get("shop", {}).get("coins", 0)

    def set_coins(self, coins):
        if "shop" not in self.data:
            self.data["shop"] = {"coins": 0, "purchases": {}}
        self.data["shop"]["coins"] = max(0, int(coins))

    def get_shop_purchases(self):
        return self.data.get("shop", {}).get("purchases", {})

    def purchase_shop_item(self, item_id):
        if "shop" not in self.data:
            self.data["shop"] = {"coins": 0, "purchases": {}}
        self.data["shop"]["purchases"][item_id] = True

    def reset_shop_purchases(self):
        """重置商店购买记录（仅用于测试）"""
        if "shop" in self.data:
            self.data["shop"]["purchases"] = {}

    # ------------------------------------------------------------------
    # 设置（T5.1）
    # ------------------------------------------------------------------
    def get_settings(self):
        """获取设置副本（含默认值补齐）"""
        settings = dict(self.DEFAULT_SETTINGS)
        settings.update(self.data.get("settings", {}))
        return settings

    def get_setting(self, key, default=None):
        if default is None:
            default = self.DEFAULT_SETTINGS.get(key)
        return self.data.get("settings", {}).get(key, default)

    def set_setting(self, key, value):
        """修改单项设置并立即落盘"""
        if "settings" not in self.data:
            self.data["settings"] = dict(self.DEFAULT_SETTINGS)
        self.data["settings"][key] = value
        return self._write()

    def update_settings(self, mapping):
        """批量修改设置并落盘"""
        if "settings" not in self.data:
            self.data["settings"] = dict(self.DEFAULT_SETTINGS)
        self.data["settings"].update(dict(mapping))
        return self._write()

    # ------------------------------------------------------------------
    # 排行榜（T4.4）
    # ------------------------------------------------------------------
    def submit_score(self, mode, entry):
        """提交一条成绩，返回是否为**新纪录**（进入 Top N）

        Args:
            mode: 'level' | 'endless' | 'timed' | 'zen'
            entry: dict，至少含 'score'
        Returns:
            int: 新纪录的名次（1-based），未进入榜单返回 -1
        """
        boards = self.data.setdefault("leaderboards", {})
        if mode not in boards or not isinstance(boards[mode], list):
            boards[mode] = []

        record = dict(entry)
        record.setdefault('date', datetime.now().strftime("%Y-%m-%d"))
        record.setdefault('score', 0)

        board = boards[mode]
        board.append(record)
        # 按分数降序（无尽模式同分时按生存时长降序）
        board.sort(key=lambda e: (e.get('score', 0),
                                  e.get('duration_ms', 0)), reverse=True)
        boards[mode] = board[:LEADERBOARD_TOP_N]

        # 判断名次
        for i, e in enumerate(boards[mode]):
            if e is record:
                return i + 1
        return -1

    def get_leaderboard(self, mode):
        return list(self.data.get("leaderboards", {}).get(mode, []))

    def get_personal_best(self, mode):
        board = self.data.get("leaderboards", {}).get(mode, [])
        return board[0].get('score', 0) if board else 0

    # ------------------------------------------------------------------
    # 工具
    # ------------------------------------------------------------------
    def flush(self):
        """显式落盘（设置变更后调用）"""
        return self._write()

    def get_save_path(self):
        """返回当前存档绝对路径（设置界面展示用）"""
        return self.SAVE_FILE
