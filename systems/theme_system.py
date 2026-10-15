"""
弹球游戏 v5.0 - 主题系统模块

管理游戏视觉主题（4 个主题）。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- P04 修复：星空/自然主题原先**每帧逐行绘制 600 次 draw.line** 生成渐变，
  现改为**预渲染为静态 Surface 并缓存**，切换时只构建一次。
- B26 修复（新发现）：霓虹主题原用 `draw.line(screen, (*CYAN, alpha), ...)`，
  但 screen 不是 SRCALPHA 表面，**alpha 通道会被完全忽略** —— 那段随机透明度
  是纯无效开销。现改为在 SRCALPHA 表面上绘制后再合成，透明度真正生效。
- B27 修复（新发现）：`switch_theme()` 原先只改内存不写盘，
  在菜单里切完主题直接退出游戏会丢失选择。现调用 flush() 立即持久化。
- 星空主题的星星闪烁改为**在预渲染层之上叠加少量动态星点**，
  保留闪烁观感但不再每帧重绘整个背景。
- 主题解锁提示返回结构化数据，便于 UI 弹出通知。
"""

import pygame
import random
from constants import *


class ThemeSystem:
    """主题系统 - 管理游戏视觉主题"""

    # 动态星点数量（叠加在预渲染背景之上，保留闪烁感）
    TWINKLE_COUNT = 26

    def __init__(self, save_system):
        self.save_system = save_system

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
                'unlock_condition': 3,      # 通关第3关解锁
                'description': '深邃的星空背景，闪烁的星星'
            },
            'neon': {
                'name': '霓虹主题',
                'background': (10, 0, 20),
                'text_color': MAGENTA,
                'accent_color': CYAN,
                'unlocked': False,
                'unlock_condition': 6,      # 通关第6关解锁
                'description': '赛博朋克风格的霓虹光效'
            },
            'nature': {
                'name': '自然主题',
                'background': (34, 139, 34),
                'text_color': WHITE,
                'accent_color': YELLOW,
                'unlocked': False,
                'unlock_condition': 9,      # 通关第9关解锁
                'description': '清新的自然绿色调'
            }
        }

        # 从存档加载主题状态
        for theme_data in save_system.get_themes():
            theme_id = theme_data.get('id')
            if theme_id in self.themes:
                self.themes[theme_id]['unlocked'] = bool(theme_data.get('unlocked', False))

        # 商店「解锁全部主题」升级（T1.4）
        try:
            from systems.shop_system import ShopSystem
            if ShopSystem(save_system).get_active_upgrades().get('unlock_themes'):
                save_system.unlock_all_themes()
                for t in self.themes.values():
                    t['unlocked'] = True
        except Exception:
            pass

        saved_theme = save_system.get_current_theme()
        # 若存档记录的主题未解锁（例如重置过存档），回退到 classic
        if saved_theme in self.themes and self.themes[saved_theme]['unlocked']:
            self.current_theme = saved_theme
        else:
            self.current_theme = 'classic'

        # ---------- P04：预渲染背景缓存 ----------
        self._bg_cache = {}
        self._build_background(self.current_theme)

        # 动态星点（叠加层，保留闪烁观感）
        self.twinkle_stars = [
            (random.randint(0, WINDOW_WIDTH),
             random.randint(0, WINDOW_HEIGHT),
             random.randint(1, 2),
             random.uniform(0, 2 * 3.14159))
            for _ in range(self.TWINKLE_COUNT)
        ]

    # ------------------------------------------------------------------
    # 背景预渲染（P04）
    # ------------------------------------------------------------------
    def _build_background(self, theme_id):
        """把主题背景渲染为静态 Surface 并缓存（只构建一次）"""
        if theme_id in self._bg_cache:
            return self._bg_cache[theme_id]

        theme = self.themes.get(theme_id) or self.themes['classic']
        bg = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))

        if theme_id == 'starry':
            bg = self._render_gradient(bg, (0, 0, 50), (0, 0, 100))
            # 静态星野
            for _ in range(90):
                x = random.randint(0, WINDOW_WIDTH - 1)
                y = random.randint(0, WINDOW_HEIGHT - 1)
                size = random.choice([1, 1, 1, 2])
                bright = random.randint(120, 235)
                pygame.draw.circle(bg, (bright, bright, bright), (x, y), size)
            # 远处星云光晕
            nebula = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            for _ in range(3):
                cx = random.randint(100, WINDOW_WIDTH - 100)
                cy = random.randint(80, WINDOW_HEIGHT - 80)
                r = random.randint(90, 170)
                pygame.draw.circle(nebula, (70, 40, 130, 26), (cx, cy), r)
                pygame.draw.circle(nebula, (40, 70, 150, 18), (cx, cy), r + 40)
            bg.blit(nebula, (0, 0))

        elif theme_id == 'nature':
            bg = self._render_gradient(bg, (20, 100, 20), (20, 180, 60))
            # 远景山丘剪影
            hill = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            for i, (base_y, color) in enumerate(((WINDOW_HEIGHT - 90, (16, 80, 16, 70)),
                                                 (WINDOW_HEIGHT - 45, (12, 60, 12, 90)))):
                pts = [(0, WINDOW_HEIGHT)]
                step = 40
                for x in range(0, WINDOW_WIDTH + step, step):
                    y = base_y + int(random.uniform(-18, 18))
                    pts.append((x, y))
                pts.append((WINDOW_WIDTH, WINDOW_HEIGHT))
                pygame.draw.polygon(hill, color, pts)
            bg.blit(hill, (0, 0))

        elif theme_id == 'neon':
            bg.fill(theme['background'])
            # B26 修复：在 SRCALPHA 表面上绘制网格，alpha 才真正生效
            grid = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            for x in range(0, WINDOW_WIDTH, 40):
                alpha = random.randint(45, 95)
                pygame.draw.line(grid, (*CYAN, alpha), (x, 0), (x, WINDOW_HEIGHT), 1)
            for y in range(0, WINDOW_HEIGHT, 40):
                alpha = random.randint(45, 95)
                pygame.draw.line(grid, (*MAGENTA, alpha), (0, y), (WINDOW_WIDTH, y), 1)
            bg.blit(grid, (0, 0))
            # 地平线辉光
            glow = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            for i in range(60):
                alpha = int(38 * (1 - i / 60))
                pygame.draw.line(glow, (*MAGENTA, alpha),
                                 (0, WINDOW_HEIGHT - i), (WINDOW_WIDTH, WINDOW_HEIGHT - i))
            bg.blit(glow, (0, 0))

        else:
            # classic：纯色 + 极淡网格，避免大面积纯白刺眼
            bg.fill(theme['background'])
            faint = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            for x in range(0, WINDOW_WIDTH, 50):
                pygame.draw.line(faint, (0, 0, 0, 8), (x, 0), (x, WINDOW_HEIGHT), 1)
            for y in range(0, WINDOW_HEIGHT, 50):
                pygame.draw.line(faint, (0, 0, 0, 8), (0, y), (WINDOW_WIDTH, y), 1)
            bg.blit(faint, (0, 0))

        self._bg_cache[theme_id] = bg
        return bg

    @staticmethod
    def _render_gradient(surface, top_color, bottom_color):
        """一次性渲染垂直渐变（替代每帧 600 次 draw.line）"""
        for y in range(WINDOW_HEIGHT):
            t = y / max(1, WINDOW_HEIGHT - 1)
            color = tuple(int(top_color[i] + (bottom_color[i] - top_color[i]) * t)
                          for i in range(3))
            pygame.draw.line(surface, color, (0, y), (WINDOW_WIDTH, y))
        return surface

    # ------------------------------------------------------------------
    def apply_background(self, screen):
        """应用主题背景（预渲染 Surface + 少量动态星点）"""
        bg = self._bg_cache.get(self.current_theme)
        if bg is None:
            bg = self._build_background(self.current_theme)
        screen.blit(bg, (0, 0))

        # 星空主题：叠加动态闪烁星点（仅 26 个，开销可忽略）
        if self.current_theme == 'starry':
            import math
            t = pygame.time.get_ticks() / 1000.0
            for x, y, size, phase in self.twinkle_stars:
                bright = int(170 + 85 * math.sin(t * 2.2 + phase))
                bright = max(90, min(255, bright))
                pygame.draw.circle(screen, (bright, bright, bright), (x, y), size)

        # 霓虹主题：叠加一条缓慢扫描的亮线，增强赛博感
        elif self.current_theme == 'neon':
            scan_y = int((pygame.time.get_ticks() / 40) % (WINDOW_HEIGHT + 120)) - 60
            scan = pygame.Surface((WINDOW_WIDTH, 24), pygame.SRCALPHA)
            for i in range(24):
                alpha = int(34 * (1 - abs(i - 12) / 12))
                pygame.draw.line(scan, (*CYAN, alpha), (0, i), (WINDOW_WIDTH, i))
            screen.blit(scan, (0, scan_y))

    # ------------------------------------------------------------------
    def get_text_color(self):
        """获取文字颜色"""
        return self.themes[self.current_theme]['text_color']

    def get_accent_color(self):
        """获取强调色"""
        return self.themes[self.current_theme]['accent_color']

    def get_theme_name(self):
        return self.themes[self.current_theme]['name']

    # ------------------------------------------------------------------
    def check_unlocks(self, current_level):
        """检查是否有新主题解锁

        Returns:
            list: 新解锁的主题字典（供 UI 弹出通知）
        """
        newly_unlocked = []
        for theme_id, theme in self.themes.items():
            cond = theme.get('unlock_condition')
            if cond and current_level >= cond and not theme['unlocked']:
                theme['unlocked'] = True
                if self.save_system.unlock_theme(theme_id):
                    self.save_system.flush()
                newly_unlocked.append(theme)
        return newly_unlocked

    def switch_theme(self, theme_id):
        """切换主题（B27 修复：立即持久化，避免退出后丢失选择）"""
        theme = self.themes.get(theme_id)
        if theme is None or not theme['unlocked']:
            return False
        self.current_theme = theme_id
        self._build_background(theme_id)
        self.save_system.set_current_theme(theme_id)
        self.save_system.flush()
        return True

    def get_unlocked_themes(self):
        """获取已解锁主题列表"""
        return {tid: t for tid, t in self.themes.items() if t['unlocked']}

    def get_all_themes(self):
        """获取所有主题列表（用于 UI 显示）"""
        return self.themes

    def clear_cache(self):
        """清空背景缓存（分辨率变化或内存回收时调用）"""
        self._bg_cache.clear()
