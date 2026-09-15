"""
弹球游戏 v3.3 - UI菜单模块
包含帮助界面、消息界面、成就界面、主题选择器、商店等UI功能
"""

import pygame
import sys
from constants import *


def show_help_screen(screen):
    """显示帮助屏幕（支持平滑滚动）"""
    font_title = load_chinese_font(48)
    font_heading = load_chinese_font(28)
    font_body = load_chinese_font(22)
    font_small = load_chinese_font(20)
    
    # 帮助内容（v3.0更新）
    help_content = [
        ("🎯 游戏目标", "在积分耗尽前达到目标分数，进入下一关"),
        ("🖱️ 基本操作", "点击鼠标左键在游戏区域生成弹球"),
        ("💰 得分规则", "球撞击墙壁：+4~18分  |  球之间相撞：+15~45分"),
        ("⚽ 球的类型", "普通球(60%)、重球(15%)、轻球(15%)"),
        ("", "炸弹球(5%)、磁铁球(3%)、彩虹球(2%)"),
        ("⚡ 特殊球效果", "H-重球:撞墙+18分 | L-轻球:速度快"),
        ("", "B-炸弹球:碰撞爆炸清球(+35分/球) | M-磁铁球:吸引其他球"),
        ("", "R-彩虹球:每次碰撞变色，得分×1.5"),
        ("🔥 连击系统", "2秒内连续碰撞获得倍率加成"),
        ("", "3连击1.1倍 | 5连击1.3倍 | 8连击1.6倍 | 12连击2.0倍"),
        ("🎁 道具系统", "碰撞有概率掉落道具，拾取获得增益"),
        ("", "❄️时间冻结:暂停扣分5秒"),
        ("", "💰积分加倍:接下来10次碰撞×1.5得分"),
        ("", "🛡️保护罩:10秒内不因低分删球"),
        ("⚽ 放置球机制", "前3个球免费（v3.0调整）"),
        ("", "第4-11个球：120分/个"),
        ("", "第12-19个球：270分/个"),
        ("", "每8个付费球价格增加150分"),
        ("⏱️ 时间惩罚", "每秒扣除30分（仅在有球在场时）"),
        ("📈 难度递增", "每2分钟，每秒扣分值增加40分"),
        (" 失败条件", "积分不足时随机删除球，所有球消失则失败"),
        ("✨ 通关条件", "达到目标分数即可通关"),
        ("", "第1关：15000分（v3.0调整）"),
        ("", "每关目标分数递增25000分"),
        ("⌨️ 快捷键", "H键：打开/关闭帮助"),
        ("", "R键：重新开始游戏"),
        ("", "N键：进入下一关（通关后）"),
        ("", "ESC键：关闭帮助"),
    ]
    
    # 滚动相关
    scroll_offset = 0  # 滚动偏移量（像素）
    scroll_speed = 3  # 每次滚动的像素数（平滑滚动）
    
    # 定义内容区域
    content_area_y = 80  # 内容区域顶部
    content_area_height = WINDOW_HEIGHT - 180  # 内容区域高度（留出底部按钮空间）
    content_padding_bottom = 50  # 底部内边距，防止最后一行被截断
    
    # 预计算每行内容的高度
    line_heights = []
    for heading, content in help_content:
        if heading:
            line_heights.append(40)  # 标题行高
        if content:
            line_heights.append(32)  # 内容行高
        else:
            line_heights.append(10)  # 空行高
    
    # 计算内容总高度（加上底部内边距）
    content_total_height = sum(line_heights) + content_padding_bottom
    
    # 计算最大滚动距离
    max_scroll = max(0, content_total_height - content_area_height)
    
    waiting = True
    
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_h or event.key == pygame.K_ESCAPE:
                    return
                # 键盘滚动（平滑）
                if event.key == pygame.K_UP or event.key == pygame.K_w:
                    scroll_offset = max(0, scroll_offset - 20)
                if event.key == pygame.K_DOWN or event.key == pygame.K_s:
                    scroll_offset = min(max_scroll, scroll_offset + 20)
            
            # 鼠标滚轮滚动（平滑）
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 4:  # 滚轮向上
                    scroll_offset = max(0, scroll_offset - 30)
                elif event.button == 5:  # 滚轮向下
                    scroll_offset = min(max_scroll, scroll_offset + 30)
                elif event.button == 1:  # 左键点击
                    mouse_x, mouse_y = event.pos
                    # 关闭按钮
                    close_rect = pygame.Rect(WINDOW_WIDTH // 2 - 60, WINDOW_HEIGHT - 60, 120, 40)
                    if close_rect.collidepoint(mouse_x, mouse_y):
                        return
            
            # 鼠标拖拽滚动（修正方向）
            if event.type == pygame.MOUSEMOTION and event.buttons[0]:  # 按住左键拖动
                # event.rel[1] 是垂直方向的移动距离，向下为正值
                # 向下拖动时应该增加scroll_offset（向下滚动）
                scroll_offset = max(0, min(max_scroll, scroll_offset + event.rel[1]))
        
        # 绘制帮助界面背景
        screen.fill(LIGHT_BLUE)
        
        # 标题（固定在顶部）
        title_text = font_title.render(" 游戏帮助", True, BLACK)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, 40))
        screen.blit(title_text, title_rect)
        
        # 绘制分割线
        pygame.draw.line(screen, BLACK, (80, 65), (WINDOW_WIDTH - 80, 65), 2)
        
        # 绘制内容区域背景（白色背景）
        content_bg_rect = pygame.Rect(60, content_area_y, WINDOW_WIDTH - 80, content_area_height)
        pygame.draw.rect(screen, WHITE, content_bg_rect)
        pygame.draw.rect(screen, BLACK, content_bg_rect, 2)  # 边框
        
        # 设置裁剪区域，确保内容不溢出白色框
        clip_rect = pygame.Rect(62, content_area_y + 2, WINDOW_WIDTH - 84, content_area_height - 4)
        old_clip = screen.get_clip()
        screen.set_clip(clip_rect)
        
        # 绘制滚动内容
        y_offset = content_area_y + 20 - scroll_offset
        
        for i, (heading, content) in enumerate(help_content):
            # 计算当前行的显示位置
            current_y = y_offset
            
            if heading:
                # 检查是否在可见区域内
                if current_y >= content_area_y - 50 and current_y <= content_area_y + content_area_height + 50:
                    heading_text = font_heading.render(heading, True, BLUE)
                    screen.blit(heading_text, (80, current_y))
                y_offset += 40
            
            if content:
                current_y = y_offset
                # 检查是否在可见区域内
                if current_y >= content_area_y - 50 and current_y <= content_area_y + content_area_height + 50:
                    content_text = font_body.render(content, True, BLACK)
                    screen.blit(content_text, (100, current_y))
                y_offset += 32
            else:
                y_offset += 10
        
        # 恢复裁剪区域
        screen.set_clip(old_clip)
        
        # 绘制滚动条（右侧）
        if max_scroll > 0:
            scrollbar_width = 10
            scrollbar_x = WINDOW_WIDTH - 25
            scrollbar_y = content_area_y
            
            # 滚动条背景
            pygame.draw.rect(screen, GRAY, (scrollbar_x, scrollbar_y, scrollbar_width, content_area_height))
            
            # 滚动条滑块高度（根据可见区域比例计算）
            slider_height = max(40, content_area_height * (content_area_height / content_total_height))
            
            # 滑块位置
            if max_scroll > 0:
                slider_y = scrollbar_y + (scroll_offset / max_scroll) * (content_area_height - slider_height)
            else:
                slider_y = scrollbar_y
            
            # 绘制滑块
            pygame.draw.rect(screen, BLUE, (scrollbar_x, int(slider_y), scrollbar_width, int(slider_height)))
        
        # 关闭按钮（固定在底部）
        close_text = font_small.render("关闭 (H/Esc)", True, WHITE)
        close_rect = pygame.Rect(WINDOW_WIDTH // 2 - 60, WINDOW_HEIGHT - 60, 120, 40)
        pygame.draw.rect(screen, RED, close_rect)
        close_text_rect = close_text.get_rect(center=close_rect.center)
        screen.blit(close_text, close_text_rect)
        
        # 滚动提示
        if max_scroll > 0:
            hint_text = font_small.render("↑↓ 或滚轮滚动 | 拖拽滚动条", True, BLACK)
            hint_rect = hint_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 90))
            screen.blit(hint_text, hint_rect)
        
        pygame.display.flip()


def show_message_screen(screen, title, message, sub_message=None):
    """显示消息屏幕（失败或通关）"""
    font_large = load_chinese_font(72)
    font_medium = load_chinese_font(36)
    font_small = load_chinese_font(24)
    
    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:  # R键重新开始
                    return "restart"
                elif event.key == pygame.K_n and sub_message:  # N键下一关
                    return "next_level"
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # 检查是否点击了按钮
                    mouse_x, mouse_y = event.pos
                    
                    # 重新开始按钮
                    restart_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 50, 200, 50)
                    if restart_rect.collidepoint(mouse_x, mouse_y):
                        return "restart"
                    
                    # 下一关按钮（如果有）
                    if sub_message:
                        next_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 120, 200, 50)
                        if next_rect.collidepoint(mouse_x, mouse_y):
                            return "next_level"
        
        screen.fill(WHITE)
        
        # 显示标题
        title_text = font_large.render(title, True, BLACK)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 100))
        screen.blit(title_text, title_rect)
        
        # 显示消息
        message_text = font_medium.render(message, True, BLACK)
        message_rect = message_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 30))
        screen.blit(message_text, message_rect)
        
        # 显示重新开始按钮
        restart_button_font = font_small
        restart_text = restart_button_font.render("重新开始 (R)", True, WHITE)
        restart_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 50, 200, 50)
        pygame.draw.rect(screen, GREEN, restart_rect)
        restart_text_rect = restart_text.get_rect(center=restart_rect.center)
        screen.blit(restart_text, restart_text_rect)
        
        # 显示下一关按钮（如果有）
        if sub_message:
            next_text = restart_button_font.render("下一关 (N)", True, WHITE)
            next_rect = pygame.Rect(WINDOW_WIDTH // 2 - 100, WINDOW_HEIGHT // 2 + 120, 200, 50)
            pygame.draw.rect(screen, BLUE, next_rect)
            next_text_rect = next_text.get_rect(center=next_rect.center)
            screen.blit(next_text, next_text_rect)
        
        pygame.display.flip()


def show_achievements_screen(screen, achievement_system):
    """显示成就列表界面
    
    Args:
        screen: pygame屏幕对象
        achievement_system: AchievementSystem实例
    """
    font_title = load_chinese_font(48)
    font_heading = load_chinese_font(32)
    font_body = load_chinese_font(24)
    font_small = load_chinese_font(20)
    
    # 获取成就列表
    achievements = achievement_system.get_achievement_list()
    completion_rate = achievement_system.get_completion_rate()
    
    # 滚动相关
    scroll_offset = 0
    item_height = 62  # 进一步减小每个成就项的高度到62
    total_items = len(achievements)
    visible_items = 6  # 可见的成就数量保持6个
    content_height = total_items * item_height
    max_scroll = max(0, content_height - visible_items * item_height)
    
    waiting = True
    
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
                
                # 键盘滚动
                if event.key == pygame.K_UP or event.key == pygame.K_w:
                    scroll_offset = max(0, scroll_offset - item_height)
                if event.key == pygame.K_DOWN or event.key == pygame.K_s:
                    scroll_offset = min(max_scroll, scroll_offset + item_height)
            
            # 鼠标滚轮
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 4:  # 滚轮向上
                    scroll_offset = max(0, scroll_offset - item_height)
                elif event.button == 5:  # 滚轮向下
                    scroll_offset = min(max_scroll, scroll_offset + item_height)
                elif event.button == 1:  # 左键点击返回
                    return
        
        # 绘制背景
        screen.fill((20, 20, 40))
        
        # 标题
        title_text = font_title.render("成就系统", True, GOLD)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, 30))  # 进一步向上移动
        screen.blit(title_text, title_rect)
        
        # 完成度
        completion_text = font_heading.render(f"完成度: {completion_rate:.1f}%", True, WHITE)
        completion_rect = completion_text.get_rect(center=(WINDOW_WIDTH // 2, 75))  # 进一步向上移动
        screen.blit(completion_text, completion_rect)
        
        # 绘制成就列表背景
        list_bg_rect = pygame.Rect(50, 105, WINDOW_WIDTH - 100, visible_items * item_height)  # 调整起始位置
        pygame.draw.rect(screen, (30, 30, 60), list_bg_rect)
        pygame.draw.rect(screen, GOLD, list_bg_rect, 2)
        
        # 绘制成就项
        y_start = 105  # 与列表背景保持一致
        for i, (ach_id, ach) in enumerate(achievements.items()):
            y_pos = y_start + i * item_height - scroll_offset
            
            # 只绘制完全在可视区域内的项（使用裁剪保护）
            # 列表背景范围: Y=105 到 Y=105+visible_items*item_height
            if y_pos < 105 - item_height or y_pos >= 105 + visible_items * item_height:
                continue
            
            # 设置裁剪区域，防止内容溢出
            clip_rect = pygame.Rect(50, 105, WINDOW_WIDTH - 100, visible_items * item_height)
            screen.set_clip(clip_rect)
            
            # 背景色
            if ach['unlocked']:
                bg_color = (50, 80, 50)  # 绿色背景表示已解锁
                status_color = GREEN
                status_text = "✓ 已解锁"
            else:
                bg_color = (40, 40, 60)  # 灰色背景表示未解锁
                status_color = GRAY
                status_text = "○ 未解锁"
            
            # 绘制项背景
            item_rect = pygame.Rect(60, y_pos, WINDOW_WIDTH - 120, item_height - 5)
            pygame.draw.rect(screen, bg_color, item_rect)
            pygame.draw.rect(screen, status_color, item_rect, 2)
            
            # 图标和名称
            icon_text = font_heading.render(ach['icon'], True, WHITE)
            screen.blit(icon_text, (80, y_pos + 6))  # 调整位置
            
            name_text = font_body.render(ach['name'], True, WHITE)
            screen.blit(name_text, (130, y_pos + 4))  # 调整位置
            
            # 描述
            desc_text = font_small.render(ach['description'], True, (200, 200, 200))
            screen.blit(desc_text, (130, y_pos + 30))  # 调整位置
            
            # 状态
            status_render = font_small.render(status_text, True, status_color)
            screen.blit(status_render, (WINDOW_WIDTH - 200, y_pos + 16))  # 调整位置
            
            # 奖励
            if ach['reward'] > 0:
                reward_text = font_small.render(f"+{ach['reward']}分", True, GOLD)
                screen.blit(reward_text, (WINDOW_WIDTH - 200, y_pos + 40))  # 调整位置
            
            # 重置裁剪区域，允许绘制滚动条等后续元素
            screen.set_clip(None)
        
        # 滚动条
        if max_scroll > 0:
            scrollbar_width = 10
            scrollbar_x = WINDOW_WIDTH - 30
            scrollbar_y = 105  # 与列表背景保持一致
            scrollbar_height = visible_items * item_height
            
            pygame.draw.rect(screen, GRAY, (scrollbar_x, scrollbar_y, scrollbar_width, scrollbar_height))
            
            slider_height = max(40, scrollbar_height * (visible_items * item_height / content_height))
            slider_y = scrollbar_y + (scroll_offset / max_scroll) * (scrollbar_height - slider_height)
            
            pygame.draw.rect(screen, GOLD, (scrollbar_x, int(slider_y), scrollbar_width, int(slider_height)))
        
        # 提示文字
        hint_text = font_small.render("ESC键返回 | ↑↓或滚轮滚动", True, WHITE)
        hint_rect = hint_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 35))
        screen.blit(hint_text, hint_rect)
        
        pygame.display.flip()


def show_themes_screen(screen, theme_system):
    """显示主题选择器界面
    
    Args:
        screen: pygame屏幕对象
        theme_system: ThemeSystem实例
    """
    font_title = load_chinese_font(48)
    font_heading = load_chinese_font(32)
    font_body = load_chinese_font(24)
    font_small = load_chinese_font(20)
    
    # 获取主题列表
    themes = theme_system.get_all_themes()
    current_theme = theme_system.current_theme
    
    waiting = True
    
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_x, mouse_y = event.pos
                    
                    # 检查是否点击了主题
                    y_start = 150
                    for i, (theme_id, theme) in enumerate(themes.items()):
                        theme_rect = pygame.Rect(100, y_start + i * 100, WINDOW_WIDTH - 200, 90)
                        
                        if theme_rect.collidepoint(mouse_x, mouse_y):
                            if theme['unlocked']:
                                theme_system.switch_theme(theme_id)
                                current_theme = theme_id
                            break
        
        # 应用当前主题背景
        theme_system.apply_background(screen)
        
        # 半透明遮罩
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        screen.blit(overlay, (0, 0))
        
        # 标题
        title_text = font_title.render("主题选择", True, theme_system.get_accent_color())
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, 50))
        screen.blit(title_text, title_rect)
        
        # 当前主题提示
        current_name = themes[current_theme]['name']
        current_text = font_heading.render(f"当前主题: {current_name}", True, WHITE)
        current_rect = current_text.get_rect(center=(WINDOW_WIDTH // 2, 100))
        screen.blit(current_text, current_rect)
        
        # 绘制主题列表
        y_start = 150
        for i, (theme_id, theme) in enumerate(themes.items()):
            y_pos = y_start + i * 100
            
            # 主题卡片背景
            card_rect = pygame.Rect(100, y_pos, WINDOW_WIDTH - 200, 90)
            
            if theme_id == current_theme:
                card_color = (*theme_system.get_accent_color(), 100)
                border_color = theme_system.get_accent_color()
            elif theme['unlocked']:
                card_color = (50, 50, 80, 150)
                border_color = GREEN
            else:
                card_color = (30, 30, 50, 150)
                border_color = GRAY
            
            # 绘制卡片
            card_surface = pygame.Surface((card_rect.width, card_rect.height), pygame.SRCALPHA)
            card_surface.fill(card_color)
            screen.blit(card_surface, card_rect.topleft)
            pygame.draw.rect(screen, border_color, card_rect, 3)
            
            # 主题名称
            name_text = font_heading.render(theme['name'], True, WHITE)
            screen.blit(name_text, (130, y_pos + 15))
            
            # 主题描述
            desc_text = font_small.render(theme['description'], True, (200, 200, 200))
            screen.blit(desc_text, (130, y_pos + 50))
            
            # 状态标识
            if theme_id == current_theme:
                status_text = font_small.render("● 当前使用", True, theme_system.get_accent_color())
            elif theme['unlocked']:
                status_text = font_small.render("✓ 已解锁 (点击切换)", True, GREEN)
            else:
                unlock_condition = theme['unlock_condition']
                status_text = font_small.render(f"🔒 通关第{unlock_condition}关解锁", True, GRAY)
            
            screen.blit(status_text, (WINDOW_WIDTH - 350, y_pos + 30))
        
        # 提示文字
        hint_text = font_small.render("ESC键返回 | 点击已解锁主题进行切换", True, WHITE)
        hint_rect = hint_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 30))
        screen.blit(hint_text, hint_rect)
        
        pygame.display.flip()


def show_shop_screen(screen, shop_system):
    """显示商店界面
    
    Args:
        screen: pygame屏幕对象
        shop_system: ShopSystem实例
    """
    font_title = load_chinese_font(48)
    font_heading = load_chinese_font(32)
    font_body = load_chinese_font(24)
    font_small = load_chinese_font(20)
    
    # 获取商品列表
    shop_items = shop_system.get_shop_items_list()
    coins = shop_system.get_coins()
    
    waiting = True
    message = None  # 购买提示信息
    
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    mouse_x, mouse_y = event.pos
                    
                    # 检查是否点击了商品 - 调整参数确保不溢出
                    y_start = 135  # 进一步向上移动
                    for i, (item_id, item) in enumerate(shop_items.items()):
                        item_rect = pygame.Rect(100, y_start + i * 80, WINDOW_WIDTH - 200, 70)  # 进一步减小高度和间距
                        
                        if item_rect.collidepoint(mouse_x, mouse_y):
                            # 尝试购买
                            success, msg = shop_system.purchase_item(item_id)
                            message = msg
                            coins = shop_system.get_coins()
                            break
        
        # 绘制背景
        screen.fill((20, 30, 40))
        
        # 标题
        title_text = font_title.render("商店", True, GOLD)
        title_rect = title_text.get_rect(center=(WINDOW_WIDTH // 2, 30))  # 进一步向上移动
        screen.blit(title_text, title_rect)
        
        # 金币显示
        coins_text = font_heading.render(f"💰 金币: {coins}", True, GOLD)
        coins_rect = coins_text.get_rect(center=(WINDOW_WIDTH // 2, 75))  # 进一步向上移动
        screen.blit(coins_text, coins_rect)
        
        # 绘制商品列表背景 - 增加高度以容纳所有商品
        list_bg_rect = pygame.Rect(50, 105, WINDOW_WIDTH - 100, 430)  # 调整位置和高度
        pygame.draw.rect(screen, (30, 40, 60), list_bg_rect)
        pygame.draw.rect(screen, GOLD, list_bg_rect, 2)
        
        # 绘制商品项
        y_start = 135  # 与点击检测保持一致
        for i, (item_id, item) in enumerate(shop_items.items()):
            y_pos = y_start + i * 80  # 使用新的间距
            
            # 商品卡片背景
            card_rect = pygame.Rect(100, y_pos, WINDOW_WIDTH - 200, 70)  # 使用新的高度
            
            if item['purchased']:
                card_color = (50, 80, 50, 150)  # 绿色背景表示已购买
                border_color = GREEN
            else:
                card_color = (40, 40, 60, 150)
                border_color = CYAN
            
            # 绘制卡片
            card_surface = pygame.Surface((card_rect.width, card_rect.height), pygame.SRCALPHA)
            card_surface.fill(card_color)
            screen.blit(card_surface, card_rect.topleft)
            pygame.draw.rect(screen, border_color, card_rect, 3)
            
            # 商品名称
            name_text = font_heading.render(item['name'], True, WHITE)
            screen.blit(name_text, (130, y_pos + 6))  # 调整文字位置
            
            # 商品描述
            desc_text = font_small.render(item['description'], True, (200, 200, 200))
            screen.blit(desc_text, (130, y_pos + 34))  # 调整文字位置
            
            # 价格和状态
            if item['purchased']:
                status_text = font_body.render("✓ 已购买", True, GREEN)
                screen.blit(status_text, (WINDOW_WIDTH - 250, y_pos + 22))  # 调整位置
            else:
                price_text = font_body.render(f"💰 {item['price']}", True, GOLD)
                screen.blit(price_text, (WINDOW_WIDTH - 250, y_pos + 22))  # 调整位置
                
                # 如果金币不足，显示提示
                if coins < item['price']:
                    insufficient_text = font_small.render("金币不足", True, RED)
                    screen.blit(insufficient_text, (WINDOW_WIDTH - 250, y_pos + 46))  # 调整位置
        
        # 显示购买提示信息
        if message:
            message_text = font_small.render(message, True, GREEN if "成功" in message else RED)
            message_rect = message_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 65))
            screen.blit(message_text, message_rect)
        
        # 提示文字
        hint_text = font_small.render("ESC键返回 | 点击商品购买", True, WHITE)
        hint_rect = hint_text.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - 35))
        screen.blit(hint_text, hint_rect)
        
        pygame.display.flip()
