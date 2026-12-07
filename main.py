"""
弹球游戏 v5.0 - 主游戏模块

v5.0 全量重写（依据 docs/game-design/v5.0迭代执行方案.md）。

本次重写一次性落实的修复：
- B01 连击倍率原先乘在**总分**上（`score = int(score * mult)`），导致每次碰撞
      把全部历史总分翻倍、指数级暴涨。现只乘当次得分，总分线性累加。
- B02 R/N 键原先 `main(level)` 后裸 `return`（返回 None），launcher 解包
      `final_score, game_won = main(...)` 必然 TypeError 崩溃。现统一返回
      3 元组 (score, won, action)。
- B03 9 种道具原先只有 3 种有效果，其余 6 种（含唯一的传说级）捡到只播特效。
      现全部实现。
- B04 保护罩原先 `'shield' in active_powerups` 只判断键存在、不比较时间，
      一旦拾取即永久生效。现统一走 ctx.is_active()。
- B05 商店升级原先从未注入主循环，花钱买的升级零效果。现全部生效。
- B06 成就 update() 原先只传 4 个位置参数，道具数/丢球数恒为默认值，
      导致 A10 永不解锁、A15 白送。现全关键字传参。
- B07 递归调用 main() 改为返回 action，由 launcher 用 while 循环驱动，
      杜绝栈溢出与内存泄漏。
- B11 飘字显示值与实际结算值原先来自不同表达式，完全对不上。现同源。
- B12 扣分计时器原先仅在「有球且未冻结」时归零，无球期间持续累积，
      重新放球瞬间连扣多次。现无条件推进 + 条件扣分。
- B13 double_score 原先撞墙路径 ×2 且不消耗次数、不判过期，与碰撞路径 ×1.5
      规则不一致。现两路径共用同一 10 次额度并走过期校验。
- B14 炸弹球原先收集索引后多次 pop 导致索引错位。现改用对象引用。
- B29（新发现）低分删球检查原先每帧执行且无冷却，60fps 下积分一跌破阈值
      就会瞬间清空所有球（等于秒杀）。现加 1 秒冷却。

同时接线 Phase 2（打击感）、Phase 3（机关/Boss/新球种）、Phase 4（多模式）。
"""

import math
import random
import sys

import pygame

from constants import *
from save_system import SaveSystem
from models import (Ball, Particle, FloatingText, PowerUp, Shockwave,
                    spawn_particles, spawn_explosion, set_density_scale,
                    AchievementBannerQueue, ComboBanner, DangerVignette)
from models.particle import LightningArc
from systems import (AchievementSystem, ThemeSystem, ShopSystem,
                     generate_level_elements, spike_bonus_active,
                     Boss, should_spawn_boss, get_audio, init_audio)
from game_logic import (check_ball_collision, find_nearest_balls,
                        generate_obstacles)
from game_context import GameContext
from ui import (draw_ui, draw_placement_preview, show_help_screen,
                show_pause_screen, show_result_screen, FontManager)

# 动作常量（main → launcher 的返回契约，修复 B02/B07）
ACTION_QUIT = 'quit'
ACTION_RESTART = 'restart'
ACTION_NEXT = 'next'
ACTION_MENU = 'menu'

# 低分删球冷却（修复 B29）
BALL_LOSS_COOLDOWN_MS = 1000


# ======================================================================
# 得分结算（B01/B11/B13 的核心修复点）
# ======================================================================
def settle_score(ctx, base, use_combo=True, x=None, y=None, color=None,
                 consume_double=True):
    """结算一次得分

    **关键**：连击倍率与道具倍率只作用于 `base`（当次得分），
    绝不可作用于 ctx.score（总分）—— 那是 v4.0.5 的指数暴涨根因。
    飘字文本与实际加分共用同一个 `gained` 变量，从根源保证一致（B11）。

    Args:
        base: 未加成的基础分
        use_combo: 是否应用连击倍率（撞墙不计连击，与原设计一致）
        consume_double: 是否消耗积分加倍额度（撞墙与碰撞共用，B13）

    Returns:
        (gained, used_precision)
    """
    mult = ctx.combo_multiplier if use_combo else 1.0
    p_mult = ctx.powerup_score_multiplier()
    used_precision = ctx.precision_charges > 0

    gained = int(round(base * mult * p_mult))

    # 积分加倍：撞墙与碰撞共用同一个次数池（修复 B13）
    if consume_double and ctx.is_active('double_score'):
        ctx.double_score_uses += 1
        if ctx.double_score_uses >= DOUBLE_SCORE_USES:
            ctx.active_powerups.pop('double_score', None)
            ctx.double_score_uses = 0

    # 精准打击：一次性消耗
    if used_precision:
        ctx.precision_charges -= 1

    if gained != 0:
        ctx.add_score(gained, x, y, color)
    return gained, used_precision


# ======================================================================
# 特效辅助
# ======================================================================
def combo_glow_color(ctx):
    """高连击时拖尾/光晕染色（T2.5）"""
    if ctx.combo >= 20:
        return MAGENTA
    if ctx.combo >= 12:
        return GOLD
    if ctx.combo >= 8:
        return ORANGE
    return None


def explosion_fx(ctx, x, y, color=RED, count=30, shake=SHAKE_EXPLODE,
                 hitstop=HITSTOP_FRAMES_BIG, rings=3, sound='explode'):
    """爆炸：粒子 + 多层冲击波 + 闪光 + 震动 + 击中停顿 + 音效"""
    ctx.particles.extend(spawn_explosion(None, x, y, color, count=count))
    ctx.add_shockwave(x, y, color, max_radius=90, lifetime=22, width=4, rings=rings)
    ctx.add_flash(x, y, radius=30, lifetime=4)
    ctx.add_shake(shake)
    ctx.trigger_hitstop(hitstop)
    if ctx.audio:
        ctx.audio.play(sound)


def remove_ball(ctx, ball, reason='bomb', score_each=0):
    """移除一个球并记录快照（供时间倒流恢复）"""
    if ball in ctx.balls:
        ctx.balls.remove(ball)
    ctx.snapshot_ball(ball)
    ctx.particles.extend(spawn_particles(None, ball.x, ball.y, ball.color, count=10))
    if score_each:
        ctx.add_score(score_each, ball.x, ball.y, DANGER_RED)
    if reason == 'lost':
        ctx.stats.balls_lost += 1
        ctx.stats.frame_balls_lost += 1


# ======================================================================
# 球种特殊效果（T3.1）
# ======================================================================
def apply_split(ctx, ball):
    """分裂球：碰撞后分裂为 2 个子球（受代数与总量双重限制）"""
    if not ball.can_split() or not ctx.can_add_ball():
        return
    for _ in range(2):
        if not ctx.can_add_ball():
            break
        child = ball.make_child()
        child.x = ball.x + random.uniform(-14, 14)
        child.y = ball.y + random.uniform(-14, 14)
        ctx.balls.append(child)
        ctx.stats.record_ball_type('split')
    ctx.particles.extend(spawn_particles(None, ball.x, ball.y, NEON_GREEN, count=8))
    ctx.add_shockwave(ball.x, ball.y, NEON_GREEN, max_radius=42, lifetime=14, rings=1)


def apply_ice(ctx, ball):
    """冰冻球：减速周围球，被减速球得分 ×1.3（风险换收益）"""
    hit = 0
    for other in ctx.balls:
        if other is ball:
            continue
        if math.hypot(other.x - ball.x, other.y - ball.y) <= ICE_BALL_RANGE:
            other.apply_slow()
            hit += 1
    if hit:
        ctx.add_shockwave(ball.x, ball.y, ICE_BLUE, max_radius=ICE_BALL_RANGE,
                          lifetime=20, width=3, rings=2)
        ctx.particles.extend(spawn_particles(None, ball.x, ball.y, ICE_BLUE, count=12))


def apply_lightning(ctx, ball):
    """闪电球：向最近的 N 个球链式跳电，每跳 +LIGHTNING_CHAIN_SCORE"""
    now = pygame.time.get_ticks()
    if now - ball.charge_timer < 350:      # 节流，避免每帧放电
        return 0
    targets = find_nearest_balls(ball, ctx.balls, count=LIGHTNING_CHAIN_COUNT,
                                 max_range=LIGHTNING_CHAIN_RANGE, exclude={ball})
    if not targets:
        return 0
    ball.charge_timer = now

    points = [(ball.x, ball.y)]
    total = 0
    for t in targets:
        points.append((t.x, t.y))
        total += LIGHTNING_CHAIN_SCORE
        ctx.particles.extend(spawn_particles(None, t.x, t.y, ELECTRIC, count=6, size=2))
        ctx.add_flash(t.x, t.y, radius=16, lifetime=3)
    ctx.arcs.append(LightningArc(points, color=ELECTRIC, lifetime=7, width=2))
    ctx.add_shake(2.0)
    if ctx.audio:
        ctx.audio.play('boss_hit')
    return total


# ======================================================================
# 炸弹球
# ======================================================================
def apply_bomb(ctx, bomb_ball, other_ball):
    """炸弹球爆炸：清除附近最近的 3 个球

    修复 B14：原实现收集**索引**后多次 pop，索引在删除过程中错位，
    可能删错球或抛 IndexError。现用 find_nearest_balls 返回**对象引用**，
    最后一次性按对象过滤。
    """
    explosion_fx(ctx, bomb_ball.x, bomb_ball.y, RED, count=30)

    victims = find_nearest_balls(bomb_ball, ctx.balls, count=BOMB_VICTIM_COUNT,
                                 max_range=BOMB_EXPLOSION_RANGE,
                                 exclude={bomb_ball, other_ball})
    for v in victims:
        ctx.particles.extend(spawn_particles(None, v.x, v.y, v.color, count=8))
        ctx.add_score(BOMB_VICTIM_SCORE, v.x, v.y, DANGER_RED)
        ctx.snapshot_ball(v)
        ctx.stats.bomb_kills += 1

    # 一次性过滤（不依赖索引）
    doomed = set(id(b) for b in victims)
    doomed.add(id(bomb_ball))
    ctx.balls[:] = [b for b in ctx.balls if id(b) not in doomed]
    ctx.snapshot_ball(bomb_ball)

    if random.random() < POWERUP_DROP_CHANCE_BOMB:
        ctx.powerups.append(PowerUp(bomb_ball.x, bomb_ball.y))
    return len(victims)


# ======================================================================
# 磁铁
# ======================================================================
def apply_magnet_ball(ctx, magnet_ball):
    """磁铁球：吸引周围球（施力后必须 clamp，修复 B09 无限加速）"""
    for other in ctx.balls:
        if other is magnet_ball:
            continue
        dist = math.hypot(other.x - magnet_ball.x, other.y - magnet_ball.y)
        if 0 < dist < MAGNET_RANGE:
            other.dx += (magnet_ball.x - other.x) / dist * MAGNET_FORCE
            other.dy += (magnet_ball.y - other.y) / dist * MAGNET_FORCE
            other.clamp_speed()


def apply_global_magnet(ctx):
    """强力磁铁道具：所有球轻微互吸（力弱于磁铁球，且封顶）"""
    balls = ctx.balls
    n = len(balls)
    if n < 2:
        return
    for i in range(n):
        a = balls[i]
        for j in range(i + 1, n):
            b = balls[j]
            dx = b.x - a.x
            dy = b.y - a.y
            dist = math.hypot(dx, dy)
            if dist <= 0 or dist > MAGNET_RANGE * 1.5:
                continue
            f = GLOBAL_MAGNET_FORCE * dx / dist, GLOBAL_MAGNET_FORCE * dy / dist
            a.dx += f[0]
            a.dy += f[1]
            b.dx -= f[0]
            b.dy -= f[1]
    for b in balls:
        b.clamp_speed()


# ======================================================================
# 道具效果（T1.3 —— B03 修复：6 种原先完全失效的道具）
# ======================================================================
def apply_powerup(ctx, powerup):
    """拾取道具并施加效果

    Returns:
        str: 道具名（用于飘字）
    """
    ptype = powerup.powerup_type
    info = PowerUp.POWERUP_TYPES[ptype]
    now = ctx.now()

    if ptype == 'freeze':
        ctx.activate_powerup('freeze', info['duration'])
    elif ptype == 'double_score':
        ctx.activate_powerup('double_score', info['duration'])
        ctx.double_score_uses = 0
    elif ptype == 'shield':
        # 修复 B04：is_active() 会比较过期时间，10 秒后准时失效
        ctx.activate_powerup('shield', info['duration'])
    elif ptype == 'speed_boost':
        ctx.activate_powerup('speed_boost', info['duration'])
        # 可逆加速：记录倍率，结束时精确还原
        for b in ctx.balls:
            b.apply_speed_scale(SPEED_BOOST_MULTIPLIER)
        ctx._speed_boost_applied = True
    elif ptype == 'magnet':
        ctx.activate_powerup('magnet', info['duration'])
    elif ptype == 'super_bomb':
        # 即时：清除最慢的 3 个球，每个 +50
        if ctx.balls:
            slowest = sorted(ctx.balls, key=lambda b: b.current_speed())
            victims = slowest[:SUPER_BOMB_VICTIM_COUNT]
            for v in victims:
                ctx.particles.extend(spawn_particles(None, v.x, v.y, RED, count=10))
                ctx.add_score(SUPER_BOMB_SCORE_EACH, v.x, v.y, RED)
                ctx.snapshot_ball(v)
            doomed = set(id(v) for v in victims)
            ctx.balls[:] = [b for b in ctx.balls if id(b) not in doomed]
            explosion_fx(ctx, powerup.x, powerup.y, RED, count=40,
                         shake=SHAKE_SUPER_BOMB, rings=3, sound='explode_big')
    elif ptype == 'rainbow_rain':
        # 充能型：接下来 N 个球免费且必为彩虹球
        ctx.rainbow_charges = max(ctx.rainbow_charges, RAINBOW_RAIN_CHARGES)
    elif ptype == 'time_rewind':
        # 即时：恢复最近删除的球
        restored = ctx.restore_balls(TIME_REWIND_BALL_COUNT)
        for b in restored:
            ctx.particles.extend(spawn_particles(None, b.x, b.y, PURPLE, count=12))
            ctx.add_shockwave(b.x, b.y, PURPLE, max_radius=50, lifetime=18, rings=2)
    elif ptype == 'precision_strike':
        # 充能型：下一次球间碰撞 ×5
        ctx.precision_charges += PRECISION_STRIKE_CHARGES

    ctx.stats.powerups_collected += 1
    ctx.stats.frame_powerups += 1
    return info['name']


def expire_speed_boost(ctx):
    """速度爆发到期：精确还原球速（避免永久加速）"""
    if getattr(ctx, '_speed_boost_applied', False):
        for b in ctx.balls:
            b.apply_speed_scale(1.0 / SPEED_BOOST_MULTIPLIER)
        ctx._speed_boost_applied = False


# ======================================================================
# 关卡机关事件处理（T3.2）
# ======================================================================
def handle_element_event(ctx, ev):
    """解释机关返回的事件字典"""
    if not ev:
        return
    kind = ev.get('type')
    pos = ev.get('position', (0, 0))
    color = ev.get('color', WHITE)

    if ev.get('shake'):
        ctx.add_shake(ev['shake'])

    score = ev.get('score', 0)
    if score:
        ctx.add_score(score, pos[0], pos[1], color)

    if ev.get('sound') and ctx.audio:
        ctx.audio.play(ev['sound'])

    ctx.particles.extend(spawn_particles(None, pos[0], pos[1], color, count=8))

    if kind == 'brick_break':
        ctx.add_shockwave(pos[0], pos[1], color, max_radius=70, lifetime=20, rings=2)
        if ev.get('drop_powerup'):
            ctx.powerups.append(PowerUp(pos[0], pos[1]))
    elif kind == 'ring_score':
        ctx.add_shockwave(pos[0], pos[1], GOLD, max_radius=60, lifetime=18, rings=2)
    elif kind == 'portal':
        ctx.add_shockwave(pos[0], pos[1], color, max_radius=48, lifetime=16, rings=1)
    elif kind == 'boost':
        ctx.add_flash(pos[0], pos[1], radius=18, lifetime=3)


# ======================================================================
# 成就
# ======================================================================
def process_achievements(ctx, ach, shop_all_bought, precision_this_frame):
    """更新成就并发放奖励（修复 B06 + 奖励真实发放）"""
    frame_powerups, frame_lost = ctx.stats.consume_frame_deltas()

    newly = ach.update(
        level=ctx.level,
        score=ctx.score,
        combo=ctx.combo,
        balls_count=len(ctx.balls),
        powerups_collected=frame_powerups,     # 本帧增量，内部累加
        ball_lost=frame_lost,
        mode=ctx.mode,
        elapsed_seconds=int(ctx.elapsed_ms / 1000),
        precision_score=precision_this_frame,
        shop_completed=shop_all_bought,
    )

    # 奖励真实发放（原实现 reward 只写存档、从未加分）
    for ach_id, reward in ach.take_pending_rewards():
        info = ach.achievements.get(ach_id, {})
        ctx.add_score(reward, None, None)
        ctx.banner_queue.push(info.get('name', ach_id),
                              info.get('description', ''), reward)
        if ctx.audio:
            ctx.audio.play('achievement')

    return newly


# ======================================================================
# 主函数
# ======================================================================
def main(level=1, mode='level'):
    """游戏主循环

    Args:
        level: 起始关卡
        mode: 'level' | 'endless' | 'timed' | 'zen'

    Returns:
        tuple: (score, won, action) —— 统一 3 元组（修复 B02）
               action ∈ {ACTION_QUIT, ACTION_RESTART, ACTION_NEXT, ACTION_MENU}
    """
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption(f"弹球游戏 v5.0 - {mode} 第{level}关")
    clock = pygame.time.Clock()

    # 离屏渲染面：震动通过偏移 blit 实现，无需改动所有绘制坐标
    render_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))

    # ---------- 系统初始化 ----------
    save_system = SaveSystem()
    settings = save_system.get_settings()

    # 音频：优先复用已初始化的全局实例（避免每进一关重新合成 29 个音色）
    audio = get_audio()
    if not getattr(audio, 'available', False):
        audio = init_audio(
            enabled=bool(settings.get('audio_enabled', True)),
            volume=float(settings.get('audio_volume', AUDIO_DEFAULT_VOLUME)))
        audio.preload_combo_range(AUDIO_COMBO_PRELOAD)
    else:
        audio.set_enabled(bool(settings.get('audio_enabled', True)))
        audio.set_volume(float(settings.get('audio_volume', AUDIO_DEFAULT_VOLUME)))

    ach = AchievementSystem(save_system)
    ach.reset_session()
    theme = ThemeSystem(save_system)
    shop = ShopSystem(save_system)

    # T1.4：商店升级注入主循环（修复 B05 —— 原先从未注入，升级零效果）
    upgrades = shop.get_active_upgrades()
    shop_all_bought = len(upgrades) >= len(shop.shop_items)

    # 应用设置
    set_density_scale(PARTICLE_DENSITY_PRESETS.get(
        settings.get('particle_density', 'high'), 1.0))
    ball_trail_enabled = bool(settings.get('ball_trail', True))

    # ---------- 上下文 ----------
    ctx = GameContext(level=level, mode=mode, upgrades=upgrades, settings=settings)
    ctx.screen = render_surface
    ctx.theme_system = theme
    ctx.audio = audio
    ctx.shake.set_enabled(bool(settings.get('screen_shake', True)))
    ctx.show_fps = bool(settings.get('show_fps', False))
    ctx.banner_queue = AchievementBannerQueue()
    ctx.danger_vignette = DangerVignette()
    ctx.personal_best = save_system.get_personal_best(mode)
    ctx._speed_boost_applied = False
    ctx._last_ball_loss = -BALL_LOSS_COOLDOWN_MS
    ctx._last_preview = 0

    # ---------- 关卡内容 ----------
    has_boss = should_spawn_boss(level, mode)
    ctx.obstacles = generate_obstacles(level, has_boss)
    ctx.level_elements = generate_level_elements(level, mode)
    if has_boss:
        ctx.boss = Boss(level)
        audio.play('boss_spawn')

    # ---------- 放置预览（T2.7）----------
    preview_ball = Ball(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2, level=level)

    help_button_rect = pygame.Rect(WINDOW_WIDTH - 100, 10, 80, 30)
    last_tick = pygame.time.get_ticks()

    # ==================================================================
    # 主循环
    # ==================================================================
    while True:
        current_time = pygame.time.get_ticks()
        dt = min(100, current_time - last_tick)     # 钳制，防止切窗后巨大 dt
        last_tick = current_time
        ctx.current_fps = clock.get_fps()

        # ---------- 击中停顿（T2.2）：跳过物理，但仍绘制并响应输入 ----------
        frozen_frame = ctx.consume_hitstop()

        # ---------- 时间推进 ----------
        if not frozen_frame:
            penalty_ticks = ctx.advance_time(dt)
            for _ in range(penalty_ticks):
                # 修复 B12：计时器无条件推进，扣分条件独立判断
                if ctx.should_apply_penalty():
                    ctx.sub_score(ctx.current_penalty())

            # 限时模式倒计时与 FEVER
            timed = ctx.update_timed(dt)
            if timed['fever_started']:
                audio.play('fever')
                ctx.combo_banner = ComboBanner("FEVER TIME!", MAGENTA, lifetime=70)
                ctx.add_shake(8.0)
            if timed['time_up']:
                return _finish(ctx, save_system, ach, shop, screen, audio,
                               won=False, action=ACTION_MENU, reason='time_up')

        # ---------- 事件 ----------
        action = _handle_events(ctx, screen, save_system, ach, shop, audio,
                                preview_ball, help_button_rect)
        if action is not None:
            if action == '__help__':
                show_help_screen(screen, audio=audio)
                last_tick = pygame.time.get_ticks()
                continue
            if action == '__pause__':
                res = _pause_flow(screen, save_system, audio, ctx)
                last_tick = pygame.time.get_ticks()
                if res == 'resume':
                    continue
                if res == 'settings':
                    continue
                if res == 'quit':
                    return _finish(ctx, save_system, ach, shop, screen, audio,
                                   won=False, action=ACTION_QUIT)
                return _finish(ctx, save_system, ach, shop, screen, audio,
                               won=False,
                               action=ACTION_RESTART if res == 'restart' else ACTION_MENU)
            if action == '__preview__':
                # 重新生成预览球（放球后刷新）
                preview_ball = _make_preview_ball(ctx, level)
                continue
            return _finish(ctx, save_system, ach, shop, screen, audio,
                           won=(action == ACTION_NEXT), action=action)

        if frozen_frame:
            _render(ctx, screen, render_surface, preview_ball,
                    ball_trail_enabled, help_button_rect)
            clock.tick(FPS)
            continue

        # ==================================================
        # 物理与玩法更新
        # ==================================================

        # ---------- 强力磁铁道具（T1.3）----------
        if ctx.global_magnet_active():
            apply_global_magnet(ctx)

        # ---------- 速度爆发到期还原 ----------
        if ctx._speed_boost_applied and not ctx.is_active('speed_boost'):
            expire_speed_boost(ctx)

        # ---------- 球移动与撞墙 ----------
        for ball in ctx.balls[:]:
            ball.move()
            if ball.check_wall_collision():
                # B08 已由 check_wall_collision 内部冷却处理
                base = ball.get_wall_score()
                # 撞墙不计连击倍率（与原设计一致），但共享道具倍率与额度（B13）
                gained, _ = settle_score(ctx, base, use_combo=False,
                                         x=ball.x, y=ball.y, color=WHITE)
                ctx.particles.extend(
                    spawn_particles(None, ball.x, ball.y, ball.color, count=5))
                ctx.add_shake(SHAKE_WALL)
                if ctx.audio and gained > 0:
                    ctx.audio.play('wall')

        # ---------- 球间碰撞 ----------
        precision_score_this_frame = 0
        n = len(ctx.balls)
        collisions = []
        for i in range(n):
            for j in range(i + 1, n):
                b1, b2 = ctx.balls[i], ctx.balls[j]
                if b1 is b2:
                    continue
                if check_ball_collision(b1, b2):
                    collisions.append((b1, b2))

        for b1, b2 in collisions:
            # 两个球都已被移除（如炸弹连锁）时跳过
            if b1 not in ctx.balls or b2 not in ctx.balls:
                continue

            mid_x = (b1.x + b2.x) / 2
            mid_y = (b1.y + b2.y) / 2

            ctx.stats.total_collisions += 1
            combo, mult, tier_up = ctx.register_collision()

            base = b1.get_collision_score() + b2.get_collision_score()

            # 尖刺区增益（T3.2）
            if spike_bonus_active(ctx.level_elements, b1) or \
               spike_bonus_active(ctx.level_elements, b2):
                base = int(base * SPIKE_SCORE_MULTIPLIER)

            had_precision = ctx.precision_charges > 0
            gained, used_precision = settle_score(
                ctx, base, use_combo=True, x=mid_x, y=mid_y,
                color=GOLD if mult > 1.0 else WHITE)
            if used_precision:
                precision_score_this_frame = max(precision_score_this_frame, gained)

            # 打击感（Phase 2）
            ctx.particles.extend(spawn_particles(None, mid_x, mid_y, b1.color, count=8))
            ctx.particles.extend(spawn_particles(None, mid_x, mid_y, b2.color, count=8))
            rings = 2 if combo >= 8 else 1
            ctx.add_shockwave(mid_x, mid_y, combo_glow_color(ctx) or WHITE,
                              max_radius=40 + min(30, combo * 2),
                              lifetime=16, width=2, rings=rings)
            ctx.add_flash(mid_x, mid_y, radius=int(14 + min(14, combo)), lifetime=3)
            ctx.add_shake(min(SHAKE_COLLISION_CAP,
                              SHAKE_COLLISION_BASE + combo * SHAKE_COLLISION_PER_COMBO))

            # 音效（T2.10：音高随连击上行）
            if ctx.audio:
                ctx.audio.play('hit', combo=combo)
                if tier_up:
                    ctx.audio.play('combo_up')

            # MAX COMBO 横幅（T2.5）
            if combo == 20 and ctx.combo_banner is None:
                ctx.combo_banner = ComboBanner("MAX COMBO!", MAGENTA, lifetime=70)
                ctx.add_shake(6.0)

            # ---------- 特殊球效果 ----------
            # 炸弹球（B14：用对象引用而非索引）
            if b1.special == 'bomb' or b2.special == 'bomb':
                bomb = b1 if b1.special == 'bomb' else b2
                other = b2 if b1.special == 'bomb' else b1
                apply_bomb(ctx, bomb, other)
                continue        # 炸弹球已移除，后续效果不再处理

            # 磁铁球
            if b1.special == 'magnet':
                apply_magnet_ball(ctx, b1)
            if b2.special == 'magnet':
                apply_magnet_ball(ctx, b2)

            # 分裂球（T3.1）
            if b1.special == 'split':
                apply_split(ctx, b1)
            if b2.special == 'split':
                apply_split(ctx, b2)

            # 冰冻球（T3.1）
            if b1.special == 'ice':
                apply_ice(ctx, b1)
            if b2.special == 'ice':
                apply_ice(ctx, b2)

            # 闪电球（T3.1）
            for lb in (b1, b2):
                if lb.special == 'lightning':
                    chain_score = apply_lightning(ctx, lb)
                    if chain_score:
                        ctx.add_score(chain_score, lb.x, lb.y, ELECTRIC)

            # 道具掉落（B10：概率取自 constants）
            if random.random() < POWERUP_DROP_CHANCE:
                ctx.powerups.append(PowerUp(
                    random.randint(50, WINDOW_WIDTH - 50),
                    random.randint(50, WINDOW_HEIGHT - 50)))

        # ---------- 连击超时检查 ----------
        if ctx.combo_timeout_check():
            pass        # 已在 register_collision 中重置

        # ---------- 障碍物 ----------
        for ob in ctx.obstacles:
            ob.update(dt)
            for ball in ctx.balls[:]:
                if ob.check_collision(ball):
                    ctx.add_score(OBSTACLE_HIT_SCORE, ball.x, ball.y, WHITE)
                    ctx.stats.obstacle_hits += 1
                    ctx.stats.total_collisions += 1
                    ctx.particles.extend(
                        spawn_particles(None, ball.x, ball.y, WHITE, count=5))
                    ctx.add_shake(SHAKE_OBSTACLE)
                    if ctx.audio:
                        ctx.audio.play('obstacle')

        # ---------- 关卡机关（T3.2）----------
        for el in ctx.level_elements[:]:
            el.update(dt)
            if not el.alive:
                ctx.level_elements.remove(el)
                continue
            for ball in ctx.balls[:]:
                ev = el.interact(ball)
                if ev:
                    if ev.get('destroy_ball'):
                        remove_ball(ctx, ball, reason='spike')
                        explosion_fx(ctx, ball.x, ball.y, DANGER_RED, count=16,
                                     shake=6.0, hitstop=HITSTOP_FRAMES_SMALL,
                                     rings=2, sound='spike')
                        if ball not in ctx.balls:
                            continue
                    handle_element_event(ctx, ev)
                if not el.alive:
                    break

        # ---------- Boss（T3.3）----------
        if ctx.boss is not None:
            ev = ctx.boss.update(dt)
            if ev:
                handle_element_event(ctx, ev)
                # Boss 逃逸：**不结束整局**。
                # 设计意图（方案 T3.3）是「避免卡关死循环」——逃逸只扣
                # BOSS_TIMEOUT_PENALTY 分（已由 handle_element_event 结算）
                # 并让 Boss 退场，玩家仍可继续靠碰撞/机关达成分数通关。
                # 若直接判负，Boss 关会变成「打不掉即出局」，与设计相悖。
                if ev.get('type') == 'boss_escaped':
                    ctx.boss = None
                    ctx.floating_texts.append(
                        FloatingText(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2,
                                     f"BOSS 逃逸 -{BOSS_TIMEOUT_PENALTY}",
                                     color=DANGER_RED, size=30))
                    ctx.combo_banner = ComboBanner("BOSS 逃跑了", DANGER_RED,
                                                   lifetime=70)
            if ctx.boss is not None and ctx.boss.check_phase():
                ctx.add_shake(6.0)
                if ctx.audio:
                    ctx.audio.play('boss_spawn')

            if ctx.boss is not None:
                for ball in ctx.balls[:]:
                    hit_ev = ctx.boss.hit(ball)
                    if hit_ev:
                        handle_element_event(ctx, hit_ev)
                        if hit_ev.get('type') == 'boss_defeated':
                            # 必掉 2 个稀有以上道具
                            for _ in range(hit_ev.get('drop_powerups', 2)):
                                p = PowerUp(ctx.boss.x + ctx.boss.width / 2,
                                            ctx.boss.y + ctx.boss.height)
                                p.powerup_type = random.choice(
                                    ['super_bomb', 'rainbow_rain',
                                     'time_rewind', 'precision_strike'])
                                ti = PowerUp.POWERUP_TYPES[p.powerup_type]
                                p.color, p.icon = ti['color'], ti['icon']
                                p.rarity, p.description = ti['rarity'], ti['description']
                                ctx.powerups.append(p)
                            explosion_fx(ctx, ctx.boss.x + ctx.boss.width / 2,
                                         ctx.boss.y, GOLD, count=50,
                                         shake=SHAKE_BOSS_DEAD,
                                         hitstop=HITSTOP_FRAMES_BIG, rings=3,
                                         sound='boss_dead')
                            ctx.combo_banner = ComboBanner("BOSS 击破!", GOLD,
                                                           lifetime=80)

            # 干扰球撞击玩家的球（不计分）
            for ib in ctx.boss.interference_balls:
                for ball in ctx.balls[:]:
                    if ib.hit_ball(ball):
                        ctx.particles.extend(
                            spawn_particles(None, ball.x, ball.y, DANGER_RED, count=6))
                        ctx.add_shake(2.0)

        # ---------- 道具更新与拾取 ----------
        ctx.powerups[:] = [p for p in ctx.powerups if p.update(dt)]

        for ball in ctx.balls[:]:
            for pu in ctx.powerups[:]:
                if math.hypot(ball.x - pu.x, ball.y - pu.y) < ball.radius + pu.radius:
                    name = apply_powerup(ctx, pu)
                    ctx.powerups.remove(pu)
                    ctx.particles.extend(
                        spawn_particles(None, pu.x, pu.y, pu.color, count=15, size=4))
                    ctx.add_shockwave(pu.x, pu.y, pu.color, max_radius=55,
                                      lifetime=18, rings=2)
                    ctx.floating_texts.append(
                        FloatingText(pu.x, pu.y, f"{pu.icon} {name}",
                                     color=pu.color, size=26))
                    ctx.add_shake(3.0)
                    if ctx.audio:
                        ctx.audio.play('powerup')
                    break

        # 清理过期道具状态
        expired = ctx.purge_expired()
        if 'speed_boost' in expired:
            expire_speed_boost(ctx)

        # ---------- 低分删球（修复 B29：加 1 秒冷却）----------
        if (ctx.has_earned_points
                and ctx.score < LOW_SCORE_BALL_REMOVE_THRESHOLD
                and ctx.balls
                and not ctx.is_active('shield')          # 修复 B04
                and current_time - ctx._last_ball_loss >= BALL_LOSS_COOLDOWN_MS):
            victim = random.choice(ctx.balls)
            remove_ball(ctx, victim, reason='lost')
            ctx._last_ball_loss = current_time
            ctx.particles.extend(
                spawn_particles(None, victim.x, victim.y, victim.color, count=8))
            ctx.add_shockwave(victim.x, victim.y, DANGER_RED, max_radius=46,
                              lifetime=16, rings=1)
            if ctx.audio:
                ctx.audio.play('ball_lost')
            ctx.break_combo()

        # ---------- 统计 ----------
        ctx.stats.max_balls = max(ctx.stats.max_balls, len(ctx.balls))

        # ---------- 成就（修复 B06 + 奖励发放）----------
        process_achievements(ctx, ach, shop_all_bought, precision_score_this_frame)

        # ---------- 主题解锁 ----------
        for t in theme.check_unlocks(level):
            ctx.banner_queue.push(f"主题解锁：{t['name']}", t['description'], 0)

        # ---------- 进度里程碑（T2.8）----------
        ms = ctx.check_milestone()
        if ms is not None and ctx.audio:
            ctx.audio.play('milestone' if ms < 1.0 else 'levelup')

        # ---------- 危险渐晕（T2.9）----------
        if ctx.danger_vignette.update(ctx.score, dt):
            if ctx.score < DANGER_CRITICAL_SCORE and current_time % 1000 < 40:
                if ctx.audio:
                    ctx.audio.play('heartbeat')

        # ---------- 特效更新 ----------
        ctx.update_effects()

        # ---------- 失败判定 ----------
        if not ctx.balls and ctx.stats.balls_placed > 0:
            return _finish(ctx, save_system, ach, shop, screen, audio,
                           won=False, action=ACTION_MENU, reason='no_balls')

        # ---------- 通关判定 ----------
        if ctx.is_level_cleared():
            ach.check_clear_achievements(level, balls_lost=ctx.stats.balls_lost)
            for ach_id, reward in ach.take_pending_rewards():
                info = ach.achievements.get(ach_id, {})
                ctx.add_score(reward)
                ctx.banner_queue.push(info.get('name', ach_id),
                                      info.get('description', ''), reward)
                if ctx.audio:
                    ctx.audio.play('achievement')
            return _finish(ctx, save_system, ach, shop, screen, audio,
                           won=True, action=ACTION_NEXT)

        # ---------- 渲染 ----------
        _render(ctx, screen, render_surface, preview_ball,
                ball_trail_enabled, help_button_rect)
        clock.tick(FPS)


# ======================================================================
# 事件处理
# ======================================================================
def _make_preview_ball(ctx, level):
    """生成下一个球的预览（彩虹雨充能时强制彩虹球）"""
    if ctx.rainbow_charges > 0:
        return Ball(0, 0, ball_type='rainbow', level=level)
    return Ball(0, 0, level=level)


def _handle_events(ctx, screen, save_system, ach, shop, audio,
                   preview_ball, help_button_rect):
    """处理输入事件

    Returns:
        None 继续 | '__help__' | '__pause__' | '__preview__' | ACTION_*
    """
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            return ACTION_QUIT

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_h:
                return '__help__'
            elif event.key == pygame.K_ESCAPE or event.key == pygame.K_p:
                return '__pause__'
            elif event.key == pygame.K_m:
                if audio:
                    on = audio.toggle()
                    save_system.set_setting('audio_enabled', on)
                    ctx.floating_texts.append(
                        FloatingText(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2,
                                     '🔊 音效开启' if on else '🔇 已静音',
                                     color=WHITE, size=26))
            elif event.key == pygame.K_r:
                # 修复 B02：返回 action，不再递归调用 main()
                return ACTION_RESTART
            elif event.key == pygame.K_n:
                if ctx.is_level_cleared() and ctx.mode == 'level':
                    return ACTION_NEXT

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if help_button_rect.collidepoint(mx, my):
                return '__help__'
            _try_place_ball(ctx, mx, my, preview_ball, audio)
            return '__preview__'

    return None


def _try_place_ball(ctx, mx, my, preview_ball, audio):
    """放置球（含免费球、彩虹雨充能、价格折扣）"""
    # 彩虹雨：接下来 N 个球免费且必为彩虹球
    free_by_rainbow = ctx.rainbow_charges > 0

    if not ctx.can_add_ball():
        if audio:
            audio.play('deny')
        ctx.floating_texts.append(
            FloatingText(mx, my, "已达球数上限", color=DANGER_RED, size=20))
        return

    if ctx.can_place_free() or free_by_rainbow:
        cost = 0
    else:
        cost = ctx.ball_price()

    if ctx.score < cost:
        if audio:
            audio.play('deny')
        ctx.floating_texts.append(
            FloatingText(mx, my, "积分不足", color=DANGER_RED, size=20))
        return

    if cost:
        ctx.sub_score(cost)
    else:
        # 免费球消耗计数（彩虹雨不消耗免费球额度）
        if ctx.can_place_free() and not free_by_rainbow:
            pass        # free_balls_left 由 balls_placed 推导，无需单独扣减

    # 使用预览球作为实际放置的球 —— 所见即所得（T2.7）
    new_ball = preview_ball
    new_ball.x = float(mx)
    new_ball.y = float(my)
    # 夹到边界内，避免卡在墙里
    new_ball.x = max(new_ball.radius, min(WINDOW_WIDTH - new_ball.radius, new_ball.x))
    new_ball.y = max(new_ball.radius, min(WINDOW_HEIGHT - new_ball.radius, new_ball.y))
    new_ball.trail.clear()

    if not ctx.can_place_free() and not free_by_rainbow:
        ctx.paid_balls += 1
    ctx.balls.append(new_ball)
    ctx.stats.balls_placed += 1
    ctx.stats.record_ball_type(new_ball.ball_type)
    ctx.has_earned_points = True

    if free_by_rainbow:
        ctx.rainbow_charges -= 1

    ctx.particles.extend(
        spawn_particles(None, new_ball.x, new_ball.y, new_ball.color, count=10))
    ctx.add_shockwave(new_ball.x, new_ball.y, new_ball.color,
                      max_radius=40, lifetime=14, rings=1)
    if audio:
        audio.play('place')


def _pause_flow(screen, save_system, audio, ctx):
    """暂停菜单（T5.2）：暂停期间不推进时间、不扣分"""
    while True:
        res = show_pause_screen(screen, audio=audio)
        if res == 'settings':
            new_settings = show_settings_screen(screen, save_system, audio=audio)
            # 实时应用设置
            ctx.shake.set_enabled(bool(new_settings.get('screen_shake', True)))
            ctx.show_fps = bool(new_settings.get('show_fps', False))
            set_density_scale(PARTICLE_DENSITY_PRESETS.get(
                new_settings.get('particle_density', 'high'), 1.0))
            if audio:
                audio.set_enabled(bool(new_settings.get('audio_enabled', True)))
                audio.set_volume(float(new_settings.get('audio_volume',
                                                         AUDIO_DEFAULT_VOLUME)))
            continue        # 回到暂停菜单
        return res


# ======================================================================
# 渲染
# ======================================================================
def _render(ctx, screen, render_surface, preview_ball, trail_enabled,
            help_button_rect):
    """渲染一帧（离屏绘制 → 带震动偏移合成到屏幕）"""
    rs = render_surface

    # 主题背景
    ctx.theme_system.apply_background(rs)

    # 关卡机关（在球之下）
    for el in ctx.level_elements:
        el.draw(rs)

    # 障碍物
    for ob in ctx.obstacles:
        ob.draw(rs)

    # Boss
    if ctx.boss is not None:
        ctx.boss.draw(rs)

    # 球体拖尾 → 球体
    glow_r = ctx.glow_radius()
    glow_c = combo_glow_color(ctx)
    for ball in ctx.balls:
        if trail_enabled:
            ball.draw_trail(rs, enabled=True, glow_color=glow_c)
    for ball in ctx.balls:
        ball.draw(rs, glow_radius=glow_r, glow_color=glow_c)

    # 道具
    for pu in ctx.powerups:
        pu.draw(rs)

    # 特效
    for sw in ctx.shockwaves:
        sw.draw(rs)
    for arc in ctx.arcs:
        arc.draw(rs)
    for p in ctx.particles:
        p.draw(rs)
    for fl in ctx.flashes:
        fl.draw(rs)
    for ft in ctx.floating_texts:
        ft.draw(rs)

    # 放置预览（T2.7）
    draw_placement_preview(rs, ctx, pygame.mouse.get_pos(), preview_ball)

    # HUD（单参数签名，T0.3）
    draw_ui(ctx)

    # 帮助按钮
    pygame.draw.rect(rs, LIGHT_BLUE, help_button_rect, 2)
    hb = FontManager.render("帮助(H)", 20, BLUE)
    rs.blit(hb, hb.get_rect(center=help_button_rect.center))

    # 低分危险渐晕（T2.9）
    if ctx.danger_vignette:
        ctx.danger_vignette.draw(rs)

    # FEVER 全屏色调（T4.3）
    if ctx.fever_active:
        fever = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 180.0)
        fever.fill((255, 180, 40, int(28 * pulse)))
        rs.blit(fever, (0, 0))

    # 成就横幅（T2.6）
    if ctx.banner_queue:
        ctx.banner_queue.draw(rs)

    # MAX COMBO / FEVER 横幅（T2.5）
    if ctx.combo_banner:
        ctx.combo_banner.draw(rs)

    # 震动合成（T2.1）
    screen.fill(BLACK)
    screen.blit(rs, ctx.shake.offset)
    pygame.display.flip()


# ======================================================================
# 结算
# ======================================================================
def _finish(ctx, save_system, ach, shop, screen, audio, won, action,
            reason=None):
    """统一结算：存档 → 金币 → 排行榜 → 结算界面 → 返回 3 元组（修复 B02/B07）"""
    stats = ctx.stats

    # 通关类成就（含 A15 零损失判定）
    if won:
        ach.check_clear_achievements(ctx.level, balls_lost=stats.balls_lost)
        for ach_id, reward in ach.take_pending_rewards():
            ctx.add_score(reward)

    # 金币（每 COIN_PER_SCORE 分 = 1 金币）
    coins_earned = 0
    if ctx.score > 0:
        coins_earned = max(0, ctx.score // COIN_PER_SCORE)
        if coins_earned:
            shop.add_coins(coins_earned)      # 内部已 flush（修复 B28）
    ctx.coins_earned = coins_earned

    # 存档
    save_payload = {
        'current_level': ctx.level,
        'session_time': ctx.elapsed_ms / 1000.0,
        'final_score': ctx.score,
        'max_combo': stats.max_combo,
        'balls_placed': stats.balls_placed,
        'collisions': stats.total_collisions,
        'powerups_collected': stats.powerups_collected,
        'bomb_kills': stats.bomb_kills,
        'balls_lost': stats.balls_lost,
        'obstacle_hits': stats.obstacle_hits,
        'highest_single_score': stats.highest_single_score,
        'ball_type_counts': stats.ball_type_counts,
        'achievements': ach.achievements,
    }
    if won:
        save_payload['game_won'] = True
    else:
        save_payload['game_played'] = True
    if ctx.mode == 'endless':
        save_payload['endless_time_ms'] = ctx.elapsed_ms
    if ctx.mode == 'timed':
        save_payload['timed_score'] = ctx.score
    save_system.save_game(save_payload)

    # 排行榜（T4.4）
    entry = {'score': ctx.score, 'level': ctx.level,
             'duration_ms': ctx.elapsed_ms, 'mode': ctx.mode}
    rank = save_system.submit_score(ctx.mode, entry)
    broke_record = rank == 1 and ctx.personal_best > 0 and ctx.score > ctx.personal_best
    if broke_record and audio:
        audio.play('record')
    elif audio:
        audio.play('levelup' if won else 'gameover')

    # 结算界面
    result = show_result_screen(
        screen, ctx, won=won, coins_earned=coins_earned,
        new_rank=rank, personal_best=ctx.personal_best, audio=audio)

    if result == 'restart':
        return ctx.score, won, ACTION_RESTART
    if result == 'next':
        return ctx.score, True, ACTION_NEXT
    if result == 'quit':
        return ctx.score, won, ACTION_QUIT
    if action == ACTION_QUIT:
        return ctx.score, won, ACTION_QUIT
    return ctx.score, won, ACTION_MENU


# ======================================================================
# 直接运行入口（兼容旧用法）
# ======================================================================
if __name__ == "__main__":
    pygame.init()
    pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))

    save_system = SaveSystem()
    highest_level = save_system.get_highest_level()

    print("弹球游戏 v5.0")
    print(f"检测到存档，最高关卡: {highest_level}")
    print(f"存档位置: {save_system.get_save_path()}")
    print("按以下键选择:")
    print(f"  1 - 闯关模式（从第{highest_level}关开始）")
    print("  2 - 从第1关重新开始")
    print("  3 - 无尽模式")
    print("  4 - 限时冲刺")
    print("  5 - 禅模式")
    print("  R - 重置存档")
    print("  ESC - 退出游戏")

    screen = pygame.display.get_surface()
    clock = pygame.time.Clock()
    font_big = FontManager.get(44)
    font_small = FontManager.get(22)

    running = True
    while running:
        screen.fill(WHITE)
        t = font_big.render("弹球游戏 v5.0", True, BLACK)
        screen.blit(t, (WINDOW_WIDTH // 2 - t.get_width() // 2, 80))
        info = font_small.render(f"最高关卡: {highest_level}", True, BLUE)
        screen.blit(info, (WINDOW_WIDTH // 2 - info.get_width() // 2, 160))

        options = [("1", f"闯关模式（第{highest_level}关）"), ("2", "从第1关开始"),
                   ("3", "无尽模式"), ("4", "限时冲刺"), ("5", "禅模式"),
                   ("R", "重置存档"), ("ESC", "退出游戏")]
        y = 220
        for k, desc in options:
            ts = font_small.render(f"[{k}] {desc}", True, BLACK)
            screen.blit(ts, (WINDOW_WIDTH // 2 - ts.get_width() // 2, y))
            y += 40
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                choice = None
                if event.key == pygame.K_1:
                    choice = (highest_level, 'level')
                elif event.key == pygame.K_2:
                    choice = (1, 'level')
                elif event.key == pygame.K_3:
                    choice = (1, 'endless')
                elif event.key == pygame.K_4:
                    choice = (1, 'timed')
                elif event.key == pygame.K_5:
                    choice = (1, 'zen')
                elif event.key == pygame.K_r:
                    if save_system.reset_save():
                        highest_level = 1
                        print("✓ 存档已重置")
                elif event.key == pygame.K_ESCAPE:
                    running = False

                if choice:
                    lv, md = choice
                    # 用 while 循环驱动，绝不递归（修复 B07）
                    while True:
                        score, won, act = main(lv, md)
                        if act == ACTION_NEXT:
                            lv += 1
                            continue
                        if act == ACTION_RESTART:
                            continue
                        break
                    highest_level = save_system.get_highest_level()

        clock.tick(FPS)

    pygame.quit()
    sys.exit()
