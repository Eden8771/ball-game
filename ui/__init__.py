"""
弹球游戏 v5.0 - UI模块

包含菜单界面与游戏内 HUD。

v5.0 新增导出：设置、暂停、排行榜、统计、模式选择、结算界面，
以及 FontManager（统一字体缓存与 emoji 混排）。
"""

from .font_manager import FontManager
from .menu import (
    show_help_screen,
    show_message_screen,
    show_achievements_screen,
    show_themes_screen,
    show_shop_screen,
    show_settings_screen,
    show_pause_screen,
    show_leaderboard_screen,
    show_stats_screen,
    show_mode_select,
    show_result_screen,
    MODES,
    MODE_LABELS,
    SETTINGS_ITEMS,
    HELP_PAGES,
)
from .hud import draw_ui, draw_placement_preview

__all__ = [
    'FontManager',
    'draw_ui', 'draw_placement_preview',
    'show_help_screen', 'show_message_screen', 'show_achievements_screen',
    'show_themes_screen', 'show_shop_screen', 'show_settings_screen',
    'show_pause_screen', 'show_leaderboard_screen', 'show_stats_screen',
    'show_mode_select', 'show_result_screen',
    'MODES', 'MODE_LABELS', 'SETTINGS_ITEMS', 'HELP_PAGES',
]
