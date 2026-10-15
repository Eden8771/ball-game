"""
弹球游戏 v5.0 - 数据模型模块
包含 Ball、Particle、PowerUp 等游戏对象类，以及 v5.0 新增的特效类
"""

from .ball import Ball
from .particle import (
    Particle,
    FloatingText,
    Shockwave,
    CollisionFlash,
    LightningArc,
    DangerVignette,
    ComboBanner,
    AchievementBanner,
    AchievementBannerQueue,
    spawn_particles,
    spawn_explosion,
    set_density_scale,
    scaled_count,
)
from .powerup import PowerUp

__all__ = [
    'Ball', 'Particle', 'FloatingText', 'PowerUp',
    'Shockwave', 'CollisionFlash', 'LightningArc', 'DangerVignette',
    'ComboBanner', 'AchievementBanner', 'AchievementBannerQueue',
    'spawn_particles', 'spawn_explosion',
    'set_density_scale', 'scaled_count',
]
