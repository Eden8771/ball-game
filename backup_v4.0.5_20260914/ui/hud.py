"""
弹球游戏 v3.2 - HUD模块
游戏内UI渲染函数（完整版）
"""

import pygame
from constants import *


def draw_ui(screen, score, target_score, level, balls_count, free_balls, paid_balls, 
            combo_counter, combo_multiplier, active_powerups, current_time, theme_system,
            total_game_time, current_penalty, time_frozen, balls_placed):
    """绘制游戏内UI（完整版）
    
    Args:
        screen: pygame屏幕对象
        score: 当前分数
        target_score: 目标分数
        level: 当前关卡
        balls_count: 球数量
        free_balls: 免费球总数
        paid_balls: 付费球数量
        combo_counter: 连击数
        combo_multiplier: 连击倍率
        active_powerups: 激活的道具字典
        current_time: 当前时间戳
        theme_system: 主题系统实例
        total_game_time: 总游戏时间（毫秒）
        current_penalty: 当前每秒扣分值
        time_frozen: 时间是否冻结
        balls_placed: 已放置的球数量
    """
    font = load_chinese_font(36)
    small_font = load_chinese_font(24)
    
    # 获取主题颜色
    text_color = theme_system.get_text_color() if theme_system else BLACK
    
    # 显示分数（带颜色变化）
    score_color = GREEN if score > 500 else (RED if score < 200 else text_color)
    score_text = font.render(f"积分: {score}", True, score_color)
    screen.blit(score_text, (10, 10))
    
    # 显示目标分数
    target_text = small_font.render(f"目标: {target_score}", True, text_color)
    screen.blit(target_text, (10, 50))
    
    # 显示关卡
    level_text = small_font.render(f"第 {level} 关", True, text_color)
    screen.blit(level_text, (10, 80))
    
    # 显示球的数量
    ball_count_text = small_font.render(f"球的数量: {balls_count}", True, text_color)
    screen.blit(ball_count_text, (10, 110))
    
    # 显示游戏时间（分钟:秒）
    total_seconds = int(total_game_time / 1000)
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    time_text = small_font.render(f"游戏时间: {minutes:02d}:{seconds:02d}", True, text_color)
    screen.blit(time_text, (10, 140))
    
    # 显示每秒扣分值
    penalty_color = RED if not time_frozen else GRAY
    penalty_status = "冻结" if time_frozen else str(current_penalty)
    penalty_text = small_font.render(f"每秒扣分: {penalty_status}", True, penalty_color)
    screen.blit(penalty_text, (10, 170))
    
    # 显示当前球价格或免费球信息
    if balls_placed < free_balls:
        free_text = small_font.render(f"免费球剩余: {free_balls - balls_placed}", True, GREEN)
        screen.blit(free_text, (10, 200))
    else:
        # 计算当前球价格（v3.0公式）
        ball_price_base = 120
        price_increase = 150
        current_ball_price = ball_price_base + (paid_balls // 8) * price_increase
        price_text = small_font.render(f"当前球价格: {current_ball_price}分", True, ORANGE)
        screen.blit(price_text, (10, 200))
        
        # 显示已付费球数量
        paid_text = small_font.render(f"已付费球: {paid_balls}", True, text_color)
        screen.blit(paid_text, (10, 230))
    
    # 显示连击信息（右上角）
    if combo_counter >= 3:
        combo_color = GOLD if combo_multiplier >= 2.0 else ORANGE
        combo_text = small_font.render(f"连击: {combo_counter}x ({combo_multiplier:.1f}倍)", True, combo_color)
        screen.blit(combo_text, (WINDOW_WIDTH - 250, 10))
    
    # 显示激活的道具状态（右上角）
    powerup_y = 40
    for ptype, end_time in active_powerups.items():
        remaining = max(0, int((end_time - current_time) / 1000))
        from models.powerup import PowerUp
        powerup_info = PowerUp.POWERUP_TYPES.get(ptype)
        if powerup_info:
            status_text = small_font.render(f"{powerup_info['icon']} {powerup_info['name']}: {remaining}秒", 
                                           True, powerup_info['color'])
            screen.blit(status_text, (WINDOW_WIDTH - 250, powerup_y))
            powerup_y += 30
    
    # 显示提示信息（底部）
    hint = small_font.render("点击空白处生成弹球", True, text_color)
    screen.blit(hint, (10, WINDOW_HEIGHT - 30))
