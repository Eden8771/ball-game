"""
弹球游戏 v5.0 - 主菜单启动器

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- B07 修复：原先用**递归** `main(level)` 实现重开/下一关，玩 20 关就是 20 层
  调用栈且每层持有上一局全部对象（内存泄漏 + 栈溢出风险）。现改为
  `run_game_loop()` 用 while 循环驱动，栈深度恒定。
- B02 修复：原先解包 `final_score, game_won = main(...)`，而 main 的 R/N 分支
  返回 None → TypeError 崩溃。现 main 统一返回 3 元组 (score, won, action)，
  由本文件按 action 决策。
- T4.1 模式选择：进入「开始游戏」后先选模式（闯关/无尽/限时/禅）与起始关卡。
- P05 修复：主菜单循环补上 clock.tick(FPS)，不再 100% CPU 空转。
- P03/B18：改用 FontManager（缓存 + emoji 混排），金币/成就等 emoji 不再显示为方框。
- 移除 `achievement_system.__init__(save_system)` 这种**用 __init__ 当重置**的
  反模式，改为重新构造实例。
- 键鼠两套重复逻辑合并为单一 action 分发。
- 新增：排行榜、统计、设置入口；重置存档需二次确认。
- 音频只初始化一次，全局复用（避免每关重新合成音色）。
"""

import sys

import pygame

from constants import *
from save_system import SaveSystem
from systems import (AchievementSystem, ThemeSystem, ShopSystem,
                     get_audio, init_audio)
from models.particle import set_density_scale
from ui import (FontManager, show_achievements_screen, show_themes_screen,
                show_shop_screen, show_settings_screen, show_leaderboard_screen,
                show_stats_screen, show_help_screen, show_mode_select)
from main import (main, ACTION_QUIT, ACTION_RESTART, ACTION_NEXT, ACTION_MENU)


# ----------------------------------------------------------------------
# 菜单项定义
# ----------------------------------------------------------------------
MENU_ITEMS = [
    ('start', '开始游戏', '1', GREEN, '选择模式与起始关卡'),
    ('leaderboard', '排行榜', 'L', GOLD, '四种模式的本地 Top 10'),
    ('achievements', '成就', 'A', GOLD, '20 个成就与解锁进度'),
    ('themes', '主题', 'T', CYAN, '4 种视觉主题'),
    ('shop', '商店', 'S', ORANGE, '用金币购买永久升级'),
    ('stats', '统计', 'D', NEON_GREEN, '累计数据与球种占比'),
    ('settings', '设置', 'O', CYAN, '音量 / 震动 / 粒子密度'),
    ('help', '帮助', 'H', LIGHT_BLUE, '玩法与数值说明'),
    ('reset', '重置存档', 'R', RED, '清空全部进度（需确认）'),
    ('quit', '退出游戏', 'ESC', RED, ''),
]

KEY_MAP = {
    pygame.K_1: 'start',
    pygame.K_l: 'leaderboard',
    pygame.K_a: 'achievements',
    pygame.K_t: 'themes',
    pygame.K_s: 'shop',
    pygame.K_d: 'stats',
    pygame.K_o: 'settings',
    pygame.K_h: 'help',
    pygame.K_r: 'reset',
    pygame.K_RETURN: 'start',
    pygame.K_ESCAPE: 'quit',
}


# ----------------------------------------------------------------------
# 设置应用
# ----------------------------------------------------------------------
def apply_settings(save_system, audio):
    """把存档中的设置应用到运行时（音量/震动/粒子密度）"""
    settings = save_system.get_settings()
    if audio:
        audio.set_enabled(bool(settings.get('audio_enabled', True)))
        audio.set_volume(float(settings.get('audio_volume', AUDIO_DEFAULT_VOLUME)))
    set_density_scale(PARTICLE_DENSITY_PRESETS.get(
        settings.get('particle_density', 'high'), 1.0))
    return settings


# ----------------------------------------------------------------------
# 游戏循环（B07 修复：while 驱动，绝不递归）
# ----------------------------------------------------------------------
def run_game_loop(mode, level, audio=None):
    """驱动一局或多局游戏

    Returns:
        'quit'  → 用户关闭窗口，程序应退出
        'menu'  → 返回主菜单
    """
    current_level = max(1, int(level))
    while True:
        score, won, action = main(current_level, mode)

        if action == ACTION_QUIT:
            return 'quit'
        if action == ACTION_NEXT:
            current_level += 1
            continue
        if action == ACTION_RESTART:
            continue
        # ACTION_MENU 或其它 → 回主菜单
        return 'menu'


# ----------------------------------------------------------------------
# 重置确认
# ----------------------------------------------------------------------
def _confirm_reset(screen, audio=None):
    """重置存档二次确认

    Returns: True 确认 / False 取消
    """
    clock = pygame.time.Clock()
    hover = {'idx': None}
    btn_w, btn_h = 180, 46
    y = WINDOW_HEIGHT // 2 + 40
    rects = [pygame.Rect(WINDOW_WIDTH // 2 - btn_w - 14, y, btn_w, btn_h),
             pygame.Rect(WINDOW_WIDTH // 2 + 14, y, btn_w, btn_h)]
    labels = ['确认重置', '取消']
    colors = [RED, GRAY]

    while True:
        clock.tick(FPS)                       # P05：菜单也要限帧
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE or event.key == pygame.K_n:
                    if audio:
                        audio.play('ui_back')
                    return False
                if event.key in (pygame.K_RETURN, pygame.K_y):
                    if audio:
                        audio.play('ui_select')
                    return True
            if event.type == pygame.MOUSEMOTION:
                hover['idx'] = None
                for i, r in enumerate(rects):
                    if r.collidepoint(event.pos):
                        hover['idx'] = i
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, r in enumerate(rects):
                    if r.collidepoint(event.pos):
                        if audio:
                            audio.play('ui_select' if i == 0 else 'ui_back')
                        return i == 0

        screen.fill((14, 17, 28))
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        screen.blit(overlay, (0, 0))

        panel = pygame.Rect(WINDOW_WIDTH // 2 - 240, WINDOW_HEIGHT // 2 - 110,
                            480, 220)
        p = pygame.Surface((panel.width, panel.height), pygame.SRCALPHA)
        pygame.draw.rect(p, (*UI_PANEL, 245), (0, 0, panel.width, panel.height),
                         border_radius=12)
        pygame.draw.rect(p, (*RED, 235), (0, 0, panel.width, panel.height),
                         width=2, border_radius=12)
        screen.blit(p, panel.topleft)

        t = FontManager.render_mixed('⚠️ 确认重置存档？', 28, RED, bold=True)
        screen.blit(t, t.get_rect(center=(WINDOW_WIDTH // 2, panel.y + 44)))
        w1 = FontManager.render('将清空关卡进度、金币、成就、', 17, WHITE)
        screen.blit(w1, w1.get_rect(center=(WINDOW_WIDTH // 2, panel.y + 84)))
        w2 = FontManager.render('主题解锁与全部统计数据，且无法撤销。', 17, WHITE)
        screen.blit(w2, w2.get_rect(center=(WINDOW_WIDTH // 2, panel.y + 108)))

        for i, r in enumerate(rects):
            hov = (hover['idx'] == i)
            bp = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
            pygame.draw.rect(bp, (*colors[i], 160 if hov else 70),
                             (0, 0, r.width, r.height), border_radius=8)
            pygame.draw.rect(bp, (*colors[i], 255), (0, 0, r.width, r.height),
                             width=3 if hov else 2, border_radius=8)
            screen.blit(bp, r.topleft)
            lt = FontManager.render(labels[i], 20, WHITE, bold=True)
            screen.blit(lt, lt.get_rect(center=r.center))

        h = FontManager.render('Enter 确认 | ESC 取消', 14, UI_TEXT_DIM)
        screen.blit(h, h.get_rect(center=(WINDOW_WIDTH // 2, panel.bottom - 18)))
        pygame.display.flip()


# ----------------------------------------------------------------------
# 主菜单
# ----------------------------------------------------------------------
def show_main_menu():
    """主菜单主循环（v5.0）"""
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption('弹球游戏 v5.0 - 主菜单')

    save_system = SaveSystem()
    settings = save_system.get_settings()

    # 音频只初始化一次，全局复用
    audio = get_audio()
    if not getattr(audio, 'available', False):
        audio = init_audio(enabled=bool(settings.get('audio_enabled', True)),
                           volume=float(settings.get('audio_volume',
                                                     AUDIO_DEFAULT_VOLUME)))
        audio.preload_combo_range(AUDIO_COMBO_PRELOAD)
    settings = apply_settings(save_system, audio)

    achievement_system = AchievementSystem(save_system)
    theme_system = ThemeSystem(save_system)
    shop_system = ShopSystem(save_system)

    print(f'弹球游戏 v5.0  存档: {save_system.get_save_path()}')
    print(f'最高关卡: {save_system.get_highest_level()}  '
          f'金币: {shop_system.get_coins()}  '
          f'成就完成度: {achievement_system.get_completion_rate():.1f}%')

    clock = pygame.time.Clock()
    hover = {'idx': None}
    banner = {'text': '', 'until': 0}

    # 菜单几何
    bw, bh, gap = 320, 44, 6
    x0 = WINDOW_WIDTH // 2 - bw // 2
    y0 = 214

    def item_rect(i):
        return pygame.Rect(x0, y0 + i * (bh + gap), bw, bh)

    def notify(text):
        banner['text'] = text
        banner['until'] = pygame.time.get_ticks() + 2600

    def do_action(action):
        """执行菜单动作。返回 'quit' 表示应退出程序，None 表示继续"""
        nonlocal achievement_system, theme_system, shop_system, settings

        if action == 'start':
            if audio:
                audio.play('ui_select')
            sel = show_mode_select(screen, save_system, audio=audio)
            if sel == 'quit':
                return 'quit'
            if not sel:
                return None
            mode, level = sel
            apply_settings(save_system, audio)
            result = run_game_loop(mode, level, audio)
            apply_settings(save_system, audio)
            # 回到菜单后刷新系统实例（金币/成就/主题可能已变化）
            achievement_system = AchievementSystem(save_system)
            theme_system = ThemeSystem(save_system)
            shop_system = ShopSystem(save_system)
            if result == 'quit':
                return 'quit'
            return None

        if action == 'leaderboard':
            if audio:
                audio.play('ui_select')
            show_leaderboard_screen(screen, save_system, audio=audio)
            return None

        if action == 'achievements':
            if audio:
                audio.play('ui_select')
            achievement_system = AchievementSystem(save_system)
            show_achievements_screen(screen, achievement_system, save_system,
                                     audio=audio)
            return None

        if action == 'themes':
            if audio:
                audio.play('ui_select')
            theme_system = ThemeSystem(save_system)
            show_themes_screen(screen, theme_system, audio=audio)
            theme_system = ThemeSystem(save_system)
            return None

        if action == 'shop':
            if audio:
                audio.play('ui_select')
            shop_system = ShopSystem(save_system)
            show_shop_screen(screen, shop_system, audio=audio)
            notify(f'金币余额 {shop_system.get_coins()}')
            return None

        if action == 'stats':
            if audio:
                audio.play('ui_select')
            show_stats_screen(screen, save_system, achievement_system, audio=audio)
            return None

        if action == 'settings':
            if audio:
                audio.play('ui_select')
            settings = show_settings_screen(screen, save_system, audio=audio)
            apply_settings(save_system, audio)
            notify('设置已保存')
            return None

        if action == 'help':
            if audio:
                audio.play('ui_select')
            show_help_screen(screen, audio=audio)
            return None

        if action == 'reset':
            if audio:
                audio.play('ui_move')
            if _confirm_reset(screen, audio=audio):
                if save_system.reset_save():
                    achievement_system = AchievementSystem(save_system)
                    theme_system = ThemeSystem(save_system)
                    shop_system = ShopSystem(save_system)
                    apply_settings(save_system, audio)
                    notify('存档已重置')
                    print('✓ 存档已重置')
            return None

        if action == 'quit':
            if audio:
                audio.play('ui_back')
            return 'quit'

        return None

    # ---------------- 主菜单循环 ----------------
    running = True
    while running:
        clock.tick(FPS)                       # P05 修复：主菜单也限帧

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break

            if event.type == pygame.KEYDOWN:
                act = KEY_MAP.get(event.key)
                if act:
                    if do_action(act) == 'quit':
                        running = False
                        break

            elif event.type == pygame.MOUSEMOTION:
                hover['idx'] = None
                for i in range(len(MENU_ITEMS)):
                    if item_rect(i).collidepoint(event.pos):
                        if hover['idx'] != i:
                            hover['idx'] = i
                            if audio:
                                audio.play('ui_move')

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for i, (key, *_rest) in enumerate(MENU_ITEMS):
                    if item_rect(i).collidepoint(event.pos):
                        if do_action(key) == 'quit':
                            running = False
                        break

        if not running:
            break

        # ---------------- 绘制 ----------------
        theme_system.apply_background(screen)
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 120))
        screen.blit(overlay, (0, 0))

        accent = theme_system.get_accent_color()

        # 标题
        title = FontManager.render_mixed('🎮 弹球游戏 v5.0', 46, accent, bold=True)
        screen.blit(title, title.get_rect(center=(WINDOW_WIDTH // 2, 52)))

        # 信息栏
        hl = save_system.get_highest_level()
        coins = shop_system.get_coins()
        rate = achievement_system.get_completion_rate()

        info_panel = pygame.Rect(WINDOW_WIDTH // 2 - 250, 92, 500, 100)
        ip = pygame.Surface((info_panel.width, info_panel.height), pygame.SRCALPHA)
        pygame.draw.rect(ip, (*UI_PANEL, 200), (0, 0, info_panel.width,
                                                info_panel.height), border_radius=10)
        pygame.draw.rect(ip, (*UI_BORDER, 220), (0, 0, info_panel.width,
                                                 info_panel.height),
                         width=2, border_radius=10)
        screen.blit(ip, info_panel.topleft)

        line1 = FontManager.render_mixed(
            f'🏆 最高关卡 第 {hl} 关        💰 金币 {coins}', 19, WHITE)
        screen.blit(line1, line1.get_rect(center=(WINDOW_WIDTH // 2, 118)))

        line2 = FontManager.render_mixed(
            f'✨ 成就完成度 {rate:.1f}%', 19, GOLD)
        screen.blit(line2, line2.get_rect(center=(WINDOW_WIDTH // 2, 146)))

        best = save_system.get_personal_best('level')
        line3 = FontManager.render_mixed(
            f'🎯 闯关最佳 {best:,} 分        🎨 {theme_system.get_theme_name()}',
            16, UI_TEXT_DIM)
        screen.blit(line3, line3.get_rect(center=(WINDOW_WIDTH // 2, 174)))

        # 菜单项
        for i, (key, label, hotkey, color, desc) in enumerate(MENU_ITEMS):
            r = item_rect(i)
            hov = (hover['idx'] == i)
            bp = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
            pygame.draw.rect(bp, (*color, 150 if hov else 62),
                             (0, 0, r.width, r.height), border_radius=8)
            pygame.draw.rect(bp, (*color, 255 if hov else 190),
                             (0, 0, r.width, r.height),
                             width=3 if hov else 2, border_radius=8)
            screen.blit(bp, r.topleft)

            txt = FontManager.render(f'[{hotkey}]  {label}', 20, WHITE, bold=True)
            screen.blit(txt, txt.get_rect(midleft=(r.x + 16, r.centery)))
            if desc:
                dt_ = FontManager.render(desc, 13, UI_TEXT_DIM)
                screen.blit(dt_, dt_.get_rect(midright=(r.right - 14, r.centery)))

        # 提示横幅
        if banner['text'] and pygame.time.get_ticks() < banner['until']:
            bt = FontManager.render(banner['text'], 17, NEON_GREEN, bold=True)
            bgw = bt.get_width() + 28
            bx = WINDOW_WIDTH // 2 - bgw // 2
            bp2 = pygame.Surface((bgw, 30), pygame.SRCALPHA)
            pygame.draw.rect(bp2, (*UI_PANEL, 220), (0, 0, bgw, 30), border_radius=8)
            pygame.draw.rect(bp2, (*NEON_GREEN, 200), (0, 0, bgw, 30),
                             width=1, border_radius=8)
            screen.blit(bp2, (bx, WINDOW_HEIGHT - 62))
            screen.blit(bt, bt.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 47)))

        # 底部提示
        hint = FontManager.render(
            '鼠标悬停/点击 或按对应快捷键 | 存档自动保存', 13, UI_TEXT_DIM)
        screen.blit(hint, hint.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 16)))

        pygame.display.flip()

    # 退出前落盘设置
    save_system.flush()
    pygame.quit()
    sys.exit()


if __name__ == '__main__':
    show_main_menu()
