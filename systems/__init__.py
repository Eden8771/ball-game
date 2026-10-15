"""
弹球游戏 v5.0 - 系统模块

包含成就、主题、障碍物、商店、音频、关卡机关、Boss 等系统管理类。
"""

from .achievement_system import AchievementSystem
from .theme_system import ThemeSystem
from .obstacle_system import MovingObstacle
from .shop_system import ShopSystem
from .audio_system import AudioSystem, get_audio, init_audio
from .level_elements import (
    LevelElement,
    BoostPad,
    Portal,
    Brick,
    ScoreRing,
    SpikeZone,
    generate_level_elements,
    spike_bonus_active,
)
from .boss_system import Boss, InterferenceBall, should_spawn_boss

__all__ = [
    'AchievementSystem', 'ThemeSystem', 'MovingObstacle', 'ShopSystem',
    'AudioSystem', 'get_audio', 'init_audio',
    'LevelElement', 'BoostPad', 'Portal', 'Brick', 'ScoreRing', 'SpikeZone',
    'generate_level_elements', 'spike_bonus_active',
    'Boss', 'InterferenceBall', 'should_spawn_boss',
]
