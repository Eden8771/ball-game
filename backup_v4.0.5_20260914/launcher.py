"""
弹球游戏 v4.0 - 主菜单启动器
提供完整的主菜单界面，包含成就、主题、商店查看功能
"""

import pygame
import sys
import os

# 导入主游戏模块和UI模块
from main import main, SaveSystem, load_chinese_font, WINDOW_WIDTH, WINDOW_HEIGHT, WHITE, BLACK, BLUE, LIGHT_BLUE, GOLD
from constants import GREEN, RED, ORANGE, CYAN
from systems import AchievementSystem, ThemeSystem, ShopSystem
from ui import show_achievements_screen, show_themes_screen, show_shop_screen

def show_main_menu():
    """显示主菜单（v4.0完整版）"""
    # 初始化存档系统并读取最高关卡
    save_system = SaveSystem()
    highest_level = save_system.get_highest_level()
    
    # 初始化成就系统、主题系统和商店系统
    achievement_system = AchievementSystem(save_system)
    theme_system = ThemeSystem(save_system)
    shop_system = ShopSystem(save_system)
    
    print(f"检测到存档，最高关卡: {highest_level}")
    print(f"当前金币: {shop_system.get_coins()}")
    print("按以下键选择:")
    print(f"  1 - 从第{highest_level}关开始")
    print(f"  2 - 从第1关重新开始")
    print(f"  A - 查看成就")
    print(f"  T - 查看主题")
    print(f"  S - 商店")
    print("  R - 重置存档")
    print("  ESC - 退出游戏")
    
    # 显示菜单
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("弹球游戏 v4.0 - 主菜单")
    
    font = load_chinese_font(48)
    small_font = load_chinese_font(24)
    
    running = True
    while running:
        # 应用当前主题背景
        theme_system.apply_background(screen)
        
        # 半透明遮罩
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 100))
        screen.blit(overlay, (0, 0))
        
        # 标题
        title = font.render("弹球游戏 v4.0", True, theme_system.get_accent_color())
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 40))
        
        # 最高关卡信息
        level_info = small_font.render(f"最高关卡: {highest_level}", True, WHITE)
        screen.blit(level_info, (WINDOW_WIDTH//2 - level_info.get_width()//2, 100))
        
        # 成就完成度
        completion_rate = achievement_system.get_completion_rate()
        achievement_info = small_font.render(f"成就完成度: {completion_rate:.1f}%", True, GOLD)
        screen.blit(achievement_info, (WINDOW_WIDTH//2 - achievement_info.get_width()//2, 130))
        
        # 金币显示
        coins = shop_system.get_coins()
        coins_info = small_font.render(f"💰 金币: {coins}", True, GOLD)
        screen.blit(coins_info, (WINDOW_WIDTH//2 - coins_info.get_width()//2, 160))
        
        # 选项按钮
        buttons = [
            ("1", f"从第{highest_level}关开始", GREEN),
            ("2", "从第1关开始", BLUE),
            ("A", "查看成就", GOLD),
            ("T", "主题选择", CYAN),
            ("S", "商店", ORANGE),
            ("R", "重置存档", RED),
            ("ESC", "退出游戏", RED)
        ]
        
        y_offset = 195  # 调整起始位置
        for key, desc, color in buttons:
            # 绘制按钮背景
            button_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, y_offset, 300, 40)  # 按钮高度减小到40
            pygame.draw.rect(screen, (*color, 100), button_rect)
            pygame.draw.rect(screen, color, button_rect, 2)
            
            # 绘制按钮文字
            text = small_font.render(f"[{key}] {desc}", True, WHITE)
            screen.blit(text, (WINDOW_WIDTH//2 - text.get_width()//2, y_offset + 8))  # 文字位置调整
            y_offset += 48  # 间距减小到48

        pygame.display.flip()
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    final_score, game_won = main(highest_level)
                    # v4.0.5修复：游戏结束后给商店增加金币（100积分=1金币）
                    if game_won and final_score > 0:
                        coins_earned = final_score // 100
                        shop_system.add_coins(coins_earned)
                        print(f"✓ 通关获得 {coins_earned} 金币")
                    highest_level = save_system.get_highest_level()
                elif event.key == pygame.K_2:
                    final_score, game_won = main(1)
                    # v4.0.5修复：游戏结束后给商店增加金币
                    if game_won and final_score > 0:
                        coins_earned = final_score // 100
                        shop_system.add_coins(coins_earned)
                        print(f"✓ 通关获得 {coins_earned} 金币")
                    highest_level = save_system.get_highest_level()
                elif event.key == pygame.K_a:
                    # 显示成就界面
                    show_achievements_screen(screen, achievement_system)
                elif event.key == pygame.K_t:
                    # 显示主题选择界面
                    show_themes_screen(screen, theme_system)
                elif event.key == pygame.K_s:
                    # 显示商店界面
                    show_shop_screen(screen, shop_system)
                elif event.key == pygame.K_r:
                    if save_system.reset_save():
                        highest_level = 1
                        achievement_system.__init__(save_system)  # 重置成就系统
                        theme_system.__init__(save_system)  # 重置主题系统
                        shop_system.__init__(save_system)  # 重置商店系统
                        print("✓ 存档已重置")
                elif event.key == pygame.K_ESCAPE:
                    running = False
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_x, mouse_y = event.pos
                    
                    # 检查按钮点击
                    y_offset = 195  # 与绘制时的起始位置保持一致
                    for key, desc, color in buttons:
                        button_rect = pygame.Rect(WINDOW_WIDTH//2 - 150, y_offset, 300, 40)  # 与绘制时保持一致
                        
                        if button_rect.collidepoint(mouse_x, mouse_y):
                            if key == "1":
                                final_score, game_won = main(highest_level)
                                # v4.0.5修复：游戏结束后给商店增加金币
                                if game_won and final_score > 0:
                                    coins_earned = final_score // 100
                                    shop_system.add_coins(coins_earned)
                                    print(f"✓ 通关获得 {coins_earned} 金币")
                                highest_level = save_system.get_highest_level()
                            elif key == "2":
                                final_score, game_won = main(1)
                                # v4.0.5修复：游戏结束后给商店增加金币
                                if game_won and final_score > 0:
                                    coins_earned = final_score // 100
                                    shop_system.add_coins(coins_earned)
                                    print(f"✓ 通关获得 {coins_earned} 金币")
                                highest_level = save_system.get_highest_level()
                            elif key == "A":
                                show_achievements_screen(screen, achievement_system)
                            elif key == "T":
                                show_themes_screen(screen, theme_system)
                            elif key == "S":
                                show_shop_screen(screen, shop_system)
                            elif key == "R":
                                if save_system.reset_save():
                                    highest_level = 1
                                    achievement_system.__init__(save_system)
                                    theme_system.__init__(save_system)
                                    shop_system.__init__(save_system)
                                    print("✓ 存档已重置")
                            elif key == "ESC":
                                running = False
                            break
                        
                        y_offset += 48  # 与绘制时的间距保持一致

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    show_main_menu()
