"""
弹球游戏 v3.2 - 主游戏模块
重构后的模块化版本，仅包含主循环和游戏逻辑
"""

import pygame
import sys
import random
import math
from datetime import datetime

# v3.2重构：导入各个模块
from constants import *
from save_system import SaveSystem
from models import Ball, Particle, FloatingText, PowerUp
from systems import AchievementSystem, ThemeSystem, MovingObstacle
from game_logic import check_ball_collision, generate_obstacles
from ui import show_help_screen, show_message_screen, draw_ui


def main(level=1):
    """主函数 - 游戏主循环
    
    Returns:
        tuple: (final_score, game_won) - 最终分数和是否通关
    """
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption(f"弹球游戏 - 第{level}关")
    clock = pygame.time.Clock()
    
    # v3.1新增：初始化存档系统
    save_system = SaveSystem()
    
    # v3.1新增：初始化成就系统
    achievement_system = AchievementSystem(save_system)
    
    # v3.1新增：初始化主题系统
    theme_system = ThemeSystem(save_system)
    
    # v3.1新增：生成障碍物（根据关卡）
    obstacles = generate_obstacles(level)
    
    balls = []
    score = 400  # v2.0: 500 → v3.0: 400 (-20%) 初始积分为400
    balls_placed = 0  # 已放置的球数量
    free_balls = 3  # v2.0: 5 → v3.0: 3 (-40%) 免费球数量减少
    paid_balls = 0  # 已付费的球数量
    
    # v3.1新增：游戏统计数据
    session_start_time = pygame.time.get_ticks()
    max_combo_achieved = 0
    max_balls_achieved = 0
    total_collisions = 0
    total_powerups_collected = 0
    total_bomb_kills = 0
    
    # 计时器用于每秒扣分
    last_time = pygame.time.get_ticks()
    second_counter = 0
    game_time_counter = 0  # 游戏总时间计时器（毫秒）- 用于2分钟周期判断
    total_game_time = 0  # 累计总游戏时间（毫秒）- 用于显示
    base_penalty = 30  # v2.0: 20 → v3.0: 30 (+50%) 基础每秒扣分值提高
    current_penalty = 30  # v2.0: 20 → v3.0: 30 (+50%) 当前每秒扣分值
    has_earned_points = False  # 标记是否曾经获得过分数（通过碰撞）
    
    # 新增：连击系统
    combo_counter = 0
    combo_multiplier = 1.0
    last_collision_time = 0
    combo_timeout = 2000  # 2秒连击超时
    
    # 新增：特效系统
    particles = []  # 粒子列表
    floating_texts = []  # 浮动文字列表
    
    # 新增：道具系统
    powerups = []  # 道具列表
    active_powerups = {}  # 激活的道具 {type: end_time}
    collision_count_since_double = 0  # 双倍得分期间的碰撞计数
    
    # 帮助按钮位置
    help_button_rect = pygame.Rect(WINDOW_WIDTH - 100, 10, 80, 30)
    
    running = True
    while running:
        # 计算时间差
        current_time = pygame.time.get_ticks()
        dt = current_time - last_time
        last_time = current_time
        
        # 累计秒数
        second_counter += dt
        game_time_counter += dt
        total_game_time += dt  # 累计总游戏时间
        
        # v3.0调整：每2分钟（120秒）增加40分的每秒扣分（原每3分钟+20分）
        if game_time_counter >= 120000:  # 120秒 = 120000毫秒
            current_penalty += 40  # v2.0: +20 → v3.0: +40 (+100%)
            game_time_counter = 0  # 重置计时器（只重置周期计时器，不影响总时间）
        
        # 检查时间冻结道具
        time_frozen = 'freeze' in active_powerups and current_time < active_powerups['freeze']
        
        # 每秒扣除当前扣分值（只有在有球的时候才扣分，且未被冻结）
        if second_counter >= 1000 and balls and not time_frozen:
            score -= current_penalty
            second_counter = 0
        
        # 处理事件
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # v3.1新增：保存游戏数据（退出）
                session_time = (pygame.time.get_ticks() - session_start_time) / 1000
                save_system.save_game({
                    'current_level': level,
                    'session_time': session_time,
                    'game_played': True,
                    'final_score': score,
                    'max_combo': max_combo_achieved,
                    'balls_placed': balls_placed,
                    'collisions': total_collisions,
                    'powerups_collected': total_powerups_collected,
                    'bomb_kills': total_bomb_kills,
                    'achievements': achievement_system.achievements
                })
                return score, False  # v4.0.5修复：返回分数和未通关状态
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_h:
                    show_help_screen(screen)
                elif event.key == pygame.K_r:
                    main(level)
                    return
                elif event.key == pygame.K_n and score >= 15000 + (level - 1) * 25000:
                    main(level + 1)
                    return
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # 左键点击
                    mouse_x, mouse_y = event.pos
                    
                    # 检查是否点击了帮助按钮
                    if help_button_rect.collidepoint(mouse_x, mouse_y):
                        show_help_screen(screen)
                        continue
                    
                    # 放置球
                    if score >= 0:
                        # 计算球的价格
                        if free_balls > 0:
                            ball_cost = 0
                            free_balls -= 1
                        else:
                            # v3.0调整：提高基础价格和增长速度
                            ball_price_base = 120  # v2.0: 100 → v3.0: 120 (+20%)
                            price_increase = 150   # v2.0: 100 → v3.0: 150 (+50%)
                            ball_cost = ball_price_base + (paid_balls // 8) * price_increase
                        
                        if score >= ball_cost:
                            score -= ball_cost
                            if free_balls <= 0:
                                paid_balls += 1
                            
                            new_ball = Ball(mouse_x, mouse_y)
                            balls.append(new_ball)
                            balls_placed += 1
                            has_earned_points = True
        
        # 更新所有球的位置
        for ball in balls[:]:  # 使用切片复制列表，避免在迭代时修改
            ball.move()
            wall_collision = ball.check_wall_collision()
            if wall_collision:
                wall_score = ball.get_wall_score()
                
                # 应用双倍得分道具
                if 'double_score' in active_powerups:
                    wall_score *= 2
                
                score += wall_score
                has_earned_points = True
                
                # 添加碰撞粒子
                for _ in range(5):
                    particles.append(Particle(ball.x, ball.y, ball.color))
                
                # 添加得分飘字
                floating_texts.append(FloatingText(ball.x, ball.y, f"+{wall_score}"))
        
        # 检测球与球之间的碰撞
        collisions_this_frame = []
        for i in range(len(balls)):
            for j in range(i + 1, len(balls)):
                if check_ball_collision(balls[i], balls[j]):
                    collisions_this_frame.append((i, j))
        
        # 处理碰撞
        for i, j in collisions_this_frame:
            ball1 = balls[i]
            ball2 = balls[j]
            
            # 计算得分
            collision_score = ball1.get_collision_score() + ball2.get_collision_score()
            
            # 应用双倍得分道具（v3.0调整：×2 → ×1.5）
            if 'double_score' in active_powerups:
                collision_score = int(collision_score * 1.5)  # v2.0: ×2 → v3.0: ×1.5 (-25%)
                collision_count_since_double += 1
                
                # 检查双倍得分是否用完
                if collision_count_since_double >= 10:
                    del active_powerups['double_score']
                    collision_count_since_double = 0
            
            score += collision_score
            has_earned_points = True
            total_collisions += 1
            
            # 连击系统
            time_since_last_collision = current_time - last_collision_time
            if time_since_last_collision < combo_timeout:
                combo_counter += 1
            else:
                combo_counter = 1
            
            last_collision_time = current_time
            
            # 计算连击倍率（v3.0平衡调整）
            if combo_counter >= 12:
                combo_multiplier = 2.0   # v2.0: 3.0 → v3.0: 2.0 (-33%)
            elif combo_counter >= 8:
                combo_multiplier = 1.6   # v2.0: 2.0 → v3.0: 1.6 (-20%)
            elif combo_counter >= 5:
                combo_multiplier = 1.3   # v2.0: 1.5 → v3.0: 1.3 (-13%)
            elif combo_counter >= 3:
                combo_multiplier = 1.1   # v2.0: 1.2 → v3.0: 1.1 (-8%)
            else:
                combo_multiplier = 1.0
            
            # 应用连击倍率
            score = int(score * combo_multiplier) if combo_multiplier > 1.0 else score
            
            # 添加碰撞粒子
            mid_x = (ball1.x + ball2.x) / 2
            mid_y = (ball1.y + ball2.y) / 2
            for _ in range(10):
                particles.append(Particle(mid_x, mid_y, ball1.color))
                particles.append(Particle(mid_x, mid_y, ball2.color))
            
            # 添加得分飘字
            display_score = int(collision_score * combo_multiplier)
            floating_texts.append(FloatingText(mid_x, mid_y, f"+{display_score}", 
                                             color=GOLD if combo_multiplier > 1.0 else WHITE))
            
            # 炸弹球爆炸效果
            if ball1.special == 'bomb' or ball2.special == 'bomb':
                # 找到炸弹球
                bomb_ball = ball1 if ball1.special == 'bomb' else ball2
                other_ball = ball2 if ball1.special == 'bomb' else ball1
                
                # 爆炸粒子效果
                for _ in range(30):
                    particles.append(Particle(bomb_ball.x, bomb_ball.y, RED, size=5))
                
                # 清除周围最近的3个球（不包括自己）
                balls_to_remove = []
                for k, other in enumerate(balls):
                    if other != bomb_ball and other != other_ball:
                        dist = math.sqrt((other.x - bomb_ball.x)**2 + (other.y - bomb_ball.y)**2)
                        if dist < 150:  # 爆炸范围
                            balls_to_remove.append((k, dist))
                
                # 按距离排序，清除最近的3个
                balls_to_remove.sort(key=lambda x: x[1])
                for k, _ in balls_to_remove[:3]:
                    if k < len(balls):
                        # 添加消除粒子
                        eliminated_ball = balls[k]
                        for _ in range(8):
                            particles.append(Particle(eliminated_ball.x, eliminated_ball.y, eliminated_ball.color))
                        balls.pop(k)
                        score += 35  # v2.0: +50 → v3.0: +35 (-30%)
                        floating_texts.append(FloatingText(eliminated_ball.x, eliminated_ball.y, "+35", color=RED))
                        total_bomb_kills += 1
                
                # 移除炸弹球
                if bomb_ball in balls:
                    balls.remove(bomb_ball)
                
                # v3.0调整：掉落道具概率从80%降至60%
                if random.random() < 0.6:  # v2.0: 0.8 → v3.0: 0.6 (-25%)
                    powerups.append(PowerUp(bomb_ball.x, bomb_ball.y))
            
            # 磁铁球效果
            if ball1.special == 'magnet' or ball2.special == 'magnet':
                magnet_ball = ball1 if ball1.special == 'magnet' else ball2
                
                # 吸引附近的球
                for other in balls:
                    if other != magnet_ball:
                        dist = math.sqrt((other.x - magnet_ball.x)**2 + (other.y - magnet_ball.y)**2)
                        if dist < 200 and dist > 0:  # 磁力范围
                            # 计算吸引力方向
                            dx = (magnet_ball.x - other.x) / dist
                            dy = (magnet_ball.y - other.y) / dist
                            force = 0.3  # 磁力强度
                            other.dx += dx * force
                            other.dy += dy * force
            
            # 随机掉落道具（v4.0.5修复：提高掉落率）
            # v4.0.5: 每50次碰撞25%概率 (0.005) - 确保玩家能获得道具体验
            if random.random() < 0.005:  # 约每50次碰撞25%概率
                powerups.append(PowerUp(random.randint(50, WINDOW_WIDTH-50), 
                                       random.randint(50, WINDOW_HEIGHT-50)))
        
        # v3.1新增：更新障碍物
        for obstacle in obstacles:
            obstacle.update()
            # 检测障碍物与球的碰撞
            for ball in balls[:]:
                if obstacle.check_collision(ball):
                    score += 12  # 障碍物碰撞得分
                    total_collisions += 1
                    # 添加少量粒子
                    for _ in range(5):
                        particles.append(Particle(ball.x, ball.y, WHITE))
        
        # v3.1新增：更新统计数据
        max_combo_achieved = max(max_combo_achieved, combo_counter)
        max_balls_achieved = max(max_balls_achieved, len(balls))
        
        # v3.1新增：检查成就解锁
        newly_unlocked = achievement_system.update(level, score, combo_counter, len(balls))
        
        # v3.1新增：检查主题解锁
        theme_system.check_unlocks(level)
        
        # 更新粒子
        particles = [p for p in particles if p.update()]
        
        # 更新浮动文字
        floating_texts = [ft for ft in floating_texts if ft.update()]
        
        # 更新道具
        powerups = [p for p in powerups if p.update(dt)]
        
        # 检测球与道具的碰撞
        for ball in balls[:]:
            for powerup in powerups[:]:
                dist = math.sqrt((ball.x - powerup.x)**2 + (ball.y - powerup.y)**2)
                if dist < ball.radius + powerup.radius:
                    # 拾取道具
                    powerup_type = powerup.powerup_type
                    
                    if powerup_type == 'freeze':
                        active_powerups['freeze'] = current_time + powerup.duration
                    elif powerup_type == 'double_score':
                        active_powerups['double_score'] = current_time + powerup.duration
                        collision_count_since_double = 0
                    elif powerup_type == 'shield':
                        active_powerups['shield'] = current_time + powerup.duration
                    
                    # 移除道具
                    powerups.remove(powerup)
                    total_powerups_collected += 1
                    
                    # 添加拾取特效
                    for _ in range(15):
                        particles.append(Particle(powerup.x, powerup.y, powerup.color, size=4))
                    
                    # 显示拾取提示
                    floating_texts.append(FloatingText(powerup.x, powerup.y, 
                                                      PowerUp.POWERUP_TYPES[powerup_type]['name'],
                                                      color=powerup.color, size=28))
                    break
        
        # 检查积分是否不足100分且有球存在（只有在曾经获得过分数后才检查）
        shield_active = 'shield' in active_powerups
        if has_earned_points and score < 100 and balls and not shield_active:
            # 随机删除一个球
            removed_index = random.randint(0, len(balls) - 1)
            removed_ball = balls.pop(removed_index)
            # 添加删除粒子
            for _ in range(8):
                particles.append(Particle(removed_ball.x, removed_ball.y, removed_ball.color))
        
        # 检查游戏状态
        if not balls and balls_placed > 0:
            # v3.1新增：保存游戏数据（失败）
            session_time = (pygame.time.get_ticks() - session_start_time) / 1000  # 转换为秒
            save_system.save_game({
                'current_level': level,
                'session_time': session_time,
                'game_played': True,
                'final_score': score,
                'max_combo': max_combo_achieved,
                'balls_placed': balls_placed,
                'collisions': total_collisions,
                'powerups_collected': total_powerups_collected,
                'bomb_kills': total_bomb_kills,
                'achievements': achievement_system.achievements
            })
            
            # 没有球了，显示失败界面
            result = show_message_screen(screen, "游戏失败", "所有球都已消失！")
            if result == "restart":
                # 重新开始当前关卡
                return main(level)
            else:
                return score, False  # v4.0.5修复：返回分数和未通关状态
        
        # 检查是否通关（v3.0调整：提高目标分数）
        # v2.0: target_score = level * 10000
        # v3.0: target_score = 15000 + (level-1) * 25000
        target_score = 15000 + (level - 1) * 25000
        if score >= target_score:
            # v3.1新增：保存游戏数据（通关）
            session_time = (pygame.time.get_ticks() - session_start_time) / 1000  # 转换为秒
            save_system.save_game({
                'current_level': level,
                'session_time': session_time,
                'game_won': True,
                'final_score': score,
                'max_combo': max_combo_achieved,
                'balls_placed': balls_placed,
                'collisions': total_collisions,
                'powerups_collected': total_powerups_collected,
                'bomb_kills': total_bomb_kills,
                'achievements': achievement_system.achievements
            })
            
            result = show_message_screen(screen, "恭喜通关！", f"已达到目标分数: {target_score}", 
                                        sub_message="下一关")
            if result == "restart":
                # 重新开始当前关卡
                return main(level)
            elif result == "next_level":
                # 进入下一关
                return main(level + 1)
            else:
                return score, True  # v4.0.5修复：返回分数和通关状态
        
        # 绘制（v3.1修改：使用主题背景）
        theme_system.apply_background(screen)
        
        # v3.1新增：绘制障碍物
        for obstacle in obstacles:
            obstacle.draw(screen)
        
        # 绘制所有球
        for ball in balls:
            ball.draw(screen)
        
        # 绘制道具
        for powerup in powerups:
            powerup.draw(screen)
        
        # 绘制粒子
        for particle in particles:
            particle.draw(screen)
        
        # 绘制浮动文字
        for ft in floating_texts:
            ft.draw(screen)
        
        # 显示UI信息（v3.2.1重构：使用完整UI函数）
        draw_ui(screen, score, target_score, level, len(balls), free_balls, paid_balls,
                combo_counter, combo_multiplier, active_powerups, current_time, theme_system,
                total_game_time, current_penalty, time_frozen, balls_placed)
        
        # 绘制帮助按钮
        pygame.draw.rect(screen, LIGHT_BLUE, help_button_rect, 2)
        help_text = load_chinese_font(24).render("帮助(H)", True, BLUE)
        help_text_rect = help_text.get_rect(center=help_button_rect.center)
        screen.blit(help_text, help_text_rect)
        
        pygame.display.flip()
        clock.tick(FPS)
    
    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    # v3.1.1修复：初始化存档系统并读取最高关卡
    save_system = SaveSystem()
    highest_level = save_system.get_highest_level()
    
    print(f"检测到存档，最高关卡: {highest_level}")
    print("按以下键选择:")
    print(f"  1 - 从第{highest_level}关开始")
    print("  2 - 从第1关重新开始")
    print("  R - 重置存档")
    print("  ESC - 退出游戏")
    
    # 显示简单菜单
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("弹球游戏 v3.2 - 主菜单")
    
    font = load_chinese_font(48)
    small_font = load_chinese_font(24)
    
    running = True
    while running:
        screen.fill(WHITE)
        
        # 标题
        title = font.render("弹球游戏 v3.2", True, BLACK)
        screen.blit(title, (WINDOW_WIDTH//2 - title.get_width()//2, 100))
        
        # 最高关卡信息
        level_info = small_font.render(f"最高关卡: {highest_level}", True, BLUE)
        screen.blit(level_info, (WINDOW_WIDTH//2 - level_info.get_width()//2, 200))
        
        # 选项
        options = [
            ("1", f"从第{highest_level}关开始"),
            ("2", "从第1关开始"),
            ("R", "重置存档"),
            ("ESC", "退出游戏")
        ]
        
        y_offset = 280
        for key, desc in options:
            text = small_font.render(f"[{key}] {desc}", True, BLACK)
            screen.blit(text, (WINDOW_WIDTH//2 - text.get_width()//2, y_offset))
            y_offset += 50
        
        pygame.display.flip()
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    main(highest_level)
                    # 游戏结束后重新显示菜单
                    highest_level = save_system.get_highest_level()
                elif event.key == pygame.K_2:
                    main(1)
                    highest_level = save_system.get_highest_level()
                elif event.key == pygame.K_r:
                    if save_system.reset_save():
                        highest_level = 1
                        print("✓ 存档已重置")
                elif event.key == pygame.K_ESCAPE:
                    running = False
    
    pygame.quit()
    sys.exit()
