"""
弹球游戏 v5.0 - HUD模块

游戏内 UI 渲染。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- T0.3 draw_ui(ctx) 单参数签名，替代原 16 个位置参数
- P03  字体改用 FontManager 缓存，不再每帧创建
- B18  含 emoji 的文本改用 render_mixed()，消除方框
- T1.4 HUD 显示已激活的商店升级（让玩家感知购买生效）
- T2.5 新增连击超时进度条（给玩家「保住连击」的明确压力）
- T2.7 新增放置预览（消除「花高价却放出轻球」的信息黑箱）
- T2.8 新增目标分进度条（平滑插值 + 达成提示）
- T2.9 低分危险状态提示
- T3.3 Boss 血条
- T4.3 限时模式倒计时
- 修复原实现球价硬编码 120/150（与 constants 实际值不一致）
"""

import pygame
from constants import *
from ui.font_manager import FontManager


# ----------------------------------------------------------------------
# 绘制辅助
# ----------------------------------------------------------------------
def _text(surf, text, size, color, pos, bold=False, mixed=None, center=False):
    """渲染并绘制文本

    mixed=None 时自动判断：含 emoji/符号则走混排渲染（修复 B18）
    """
    if mixed is None:
        mixed = any(ord(c) >= FontManager.SYMBOL_THRESHOLD for c in str(text))
    if mixed:
        ts = FontManager.render_mixed(text, size, color, bold)
    else:
        ts = FontManager.render(text, size, color, bold)
    if center:
        surf.blit(ts, ts.get_rect(center=pos))
    else:
        surf.blit(ts, pos)
    return ts


def _panel(surf, rect, bg=UI_PANEL, border=UI_BORDER, alpha=200, radius=8, width=2):
    """绘制半透明圆角面板（保证任何主题下文字都可读）"""
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, (*bg, alpha), (0, 0, rect.width, rect.height),
                     border_radius=radius)
    if border and width:
        pygame.draw.rect(panel, (*border, 235), (0, 0, rect.width, rect.height),
                         width=width, border_radius=radius)
    surf.blit(panel, rect.topleft)


def _progress_bar(surf, rect, ratio, color, bg=(16, 18, 28), border=None):
    """绘制进度条"""
    ratio = max(0.0, min(1.0, float(ratio)))
    pygame.draw.rect(surf, bg, rect, border_radius=4)
    if ratio > 0:
        fill_w = max(1, int(rect.width * ratio))
        pygame.draw.rect(surf, color, (rect.x, rect.y, fill_w, rect.height),
                         border_radius=4)
    if border:
        pygame.draw.rect(surf, border, rect, 1, border_radius=4)


def _ball_name(ball_type):
    """获取球中文名（函数内导入，避免 HUD ↔ models 循环依赖）"""
    try:
        from models.ball import Ball
        return Ball.BALL_TYPES.get(ball_type, {}).get('name', '')
    except Exception:
        return ''


# ----------------------------------------------------------------------
# 左侧信息面板
# ----------------------------------------------------------------------
def _draw_left_panel(surf, ctx):
    """左侧：积分 / 目标 / 关卡 / 球数 / 时间 / 扣分 / 球价 / 升级"""
    theme = ctx.theme_system
    text_color = theme.get_text_color() if theme else BLACK

    upgrade_labels = _upgrade_labels(ctx)
    panel_h = 302 if upgrade_labels else 274
    _panel(surf, pygame.Rect(6, 6, 234, panel_h), alpha=190)

    x = 16
    y = 14

    # ---- 积分（带颜色变化 + 低分闪烁，T2.9）----
    if ctx.score < DANGER_CRITICAL_SCORE:
        score_color = DANGER_RED
    elif ctx.score < DANGER_SCORE_THRESHOLD:
        score_color = ORANGE
    elif ctx.score > 5000:
        score_color = NEON_GREEN
    else:
        score_color = text_color

    if ctx.score < DANGER_SCORE_THRESHOLD and (pygame.time.get_ticks() // 400) % 2 == 0:
        score_color = DANGER_RED

    _text(surf, f"积分 {ctx.score}", 27, score_color, (x, y), bold=True)
    y += 36

    # ---- 目标分 / 模式名 ----
    if ctx.target_score:
        _text(surf, f"目标 {ctx.target_score}", 17, UI_TEXT_DIM, (x, y))
    else:
        _text(surf, ctx.mode_name, 17, GOLD, (x, y))
    y += 23

    # ---- 关卡 / 倒计时 / 生存时长 ----
    if ctx.mode == 'level':
        _text(surf, f"第 {ctx.level} 关", 17, text_color, (x, y))
    elif ctx.mode == 'timed':
        remain = ctx.remaining_seconds_timed()
        col = DANGER_RED if remain <= 30 else text_color
        _text(surf, f"剩余 {remain // 60:02d}:{remain % 60:02d}", 17, col, (x, y))
    else:
        elapsed = int(ctx.elapsed_ms / 1000)
        _text(surf, f"已坚持 {elapsed // 60:02d}:{elapsed % 60:02d}", 17, text_color, (x, y))
    y += 23

    # ---- 球数 ----
    _text(surf, f"球 {ctx.ball_count()}/{MAX_BALLS_ON_FIELD}", 17, text_color, (x, y))
    y += 23

    # ---- 游戏时间 ----
    total_seconds = int(ctx.elapsed_ms / 1000)
    _text(surf, f"时间 {total_seconds // 60:02d}:{total_seconds % 60:02d}",
          17, text_color, (x, y))
    y += 23

    # ---- 每秒扣分（数值取自 ctx：已含商店减免与硬上限）----
    penalty = ctx.current_penalty()
    # 用 is_no_penalty 而非 is_zen：限时冲刺同样不扣分，
    # 否则会显示「扣分 0/秒」这种自相矛盾的文案。
    if ctx.is_no_penalty:
        _text(surf, "扣分 无", 17, GRAY, (x, y))
    elif ctx.time_frozen():
        _text(surf, "扣分 ❄️ 冻结中", 17, CYAN, (x, y))
    else:
        col = DANGER_RED if penalty >= 150 else (ORANGE if penalty >= 80 else text_color)
        _text(surf, f"扣分 {penalty}/秒", 17, col, (x, y))
        if penalty >= PENALTY_CAP:
            _text(surf, "已达上限", 12, GRAY, (x + 104, y + 3))
    y += 23

    # ---- 球价 / 免费球（修复：原实现硬编码 120/150）----
    if ctx.can_place_free():
        _text(surf, f"免费球剩余 {ctx.free_balls_left()}", 17, NEON_GREEN, (x, y))
    else:
        price = ctx.ball_price()
        affordable = ctx.score >= price
        _text(surf, f"球价 {price}分", 17, NEON_GREEN if affordable else DANGER_RED, (x, y))
        if not affordable:
            _text(surf, "积分不足", 12, DANGER_RED, (x + 96, y + 3))
    y += 25

    # ---- 已激活的商店升级（T1.4：让玩家感知购买确实生效）----
    if upgrade_labels:
        pygame.draw.line(surf, UI_BORDER, (x, y), (x + 208, y), 1)
        y += 6
        _text(surf, "商店升级", 13, GOLD, (x, y), bold=True)
        y += 19
        for label in upgrade_labels:
            _text(surf, f"· {label}", 13, UI_TEXT_DIM, (x + 4, y))
            y += 17


def _upgrade_labels(ctx):
    """把商店升级翻译成可读标签"""
    labels = []
    up = ctx.upgrades or {}
    if up.get('initial_score_bonus'):
        labels.append(f"初始积分 +{int(up['initial_score_bonus'])}")
    if up.get('free_ball_bonus'):
        labels.append(f"免费球 +{int(up['free_ball_bonus'])}")
    if up.get('penalty_reduction'):
        labels.append(f"扣分减免 {int(up['penalty_reduction'] * 100)}%")
    if up.get('ball_price_discount'):
        labels.append(f"球价折扣 {int(up['ball_price_discount'] * 100)}%")
    if up.get('unlock_themes'):
        labels.append("全部主题已解锁")
    return labels


# ----------------------------------------------------------------------
# 右上角：连击 + 道具
# ----------------------------------------------------------------------
def _draw_combo(surf, ctx):
    """连击信息与超时进度条（T2.5）"""
    if ctx.combo < 1:
        return

    x_right = WINDOW_WIDTH - 12
    y = 12

    mult = ctx.combo_multiplier
    if mult >= 3.0:
        color = MAGENTA
    elif mult >= 2.0:
        color = GOLD
    elif mult >= 1.5:
        color = ORANGE
    else:
        color = WHITE

    # 即将超时时脉动放大，制造紧迫感
    progress = ctx.combo_progress()
    pulse = 1.0 + (0.3 if progress < 0.3 else 0.0)
    size = max(16, int(25 * pulse))

    ts = FontManager.render(f"{ctx.combo} 连击", size, color, bold=True)
    surf.blit(ts, ts.get_rect(topright=(x_right, y)))
    y += size + 1

    if mult > 1.0:
        ms = FontManager.render(f"得分 ×{mult:.1f}", 16, GOLD, bold=True)
        surf.blit(ms, ms.get_rect(topright=(x_right, y)))
        y += 19

    # 连击超时进度条：满格 → 空
    bar_w = 112
    bar_rect = pygame.Rect(x_right - bar_w, y + 2, bar_w, 5)
    bar_color = DANGER_RED if progress < 0.3 else (ORANGE if progress < 0.6 else GOLD)
    _progress_bar(surf, bar_rect, progress, bar_color, border=UI_BORDER)


def _draw_active_powerups(surf, ctx):
    """激活的道具状态（右上角，连击下方）"""
    from models.powerup import PowerUp

    x_right = WINDOW_WIDTH - 14
    y = 104 if ctx.combo >= 1 else 16

    entries = []
    for ptype in list(ctx.active_powerups.keys()):
        info = PowerUp.POWERUP_TYPES.get(ptype)
        if not info:
            continue
        remaining = ctx.remaining_seconds(ptype)
        total_s = max(1, info.get('duration', 1000)) / 1000.0
        entries.append((f"{info['icon']} {info['name']} {remaining}s",
                        info['color'], min(1.0, remaining / total_s)))

    # 充能型道具（无持续时间）单独显示，不画进度条
    if ctx.rainbow_charges > 0:
        entries.append((f"🌈 彩虹雨 ×{ctx.rainbow_charges}", PINK, None))
    if ctx.precision_charges > 0:
        entries.append((f"🎯 精准打击 ×{ctx.precision_charges}", ORANGE, None))

    for text, color, ratio in entries:
        ts = FontManager.render_mixed(text, 15, color)
        surf.blit(ts, ts.get_rect(topright=(x_right, y)))
        if ratio is not None:
            _progress_bar(surf, pygame.Rect(x_right - 110, y + 19, 110, 3),
                          ratio, color)
            y += 27
        else:
            y += 22


# ----------------------------------------------------------------------
# 顶部：目标分进度条（T2.8）
# ----------------------------------------------------------------------
def _draw_progress_bar(surf, ctx):
    """屏幕顶部目标分进度条（平滑插值）"""
    if not ctx.target_score:
        return

    ratio = ctx.progress_ratio() or 0.0
    # 平滑插值，避免数字跳动
    if not hasattr(ctx, '_smooth_ratio'):
        ctx._smooth_ratio = 0.0
    ctx._smooth_ratio += (ratio - ctx._smooth_ratio) * 0.12

    bar_w = 300
    bar_rect = pygame.Rect((WINDOW_WIDTH - bar_w) // 2, 8, bar_w, 10)

    if ctx._smooth_ratio >= 1.0:
        # 达成目标：金光脉动
        phase = abs((pygame.time.get_ticks() % 800) / 800.0 * 2 - 1)
        color = (255, int(215 * (0.6 + 0.4 * phase)), int(80 * phase))
    elif ctx._smooth_ratio >= 0.8:
        color = GOLD
    elif ctx._smooth_ratio >= 0.5:
        color = NEON_GREEN
    else:
        color = CYAN

    _progress_bar(surf, bar_rect, ctx._smooth_ratio, color, border=UI_BORDER)

    pct = int(ctx._smooth_ratio * 100)
    ts = FontManager.render(f"{pct}%", 13, UI_TEXT_DIM)
    surf.blit(ts, (bar_rect.right + 8, bar_rect.centery - ts.get_height() // 2))

    if ctx._smooth_ratio >= 1.0:
        _text(surf, "已达标！按 N 进入下一关", 14, GOLD,
              (WINDOW_WIDTH // 2, 32), center=True, bold=True)


# ----------------------------------------------------------------------
# 底部提示与 FPS
# ----------------------------------------------------------------------
def _draw_bottom_hints(surf, ctx):
    theme = ctx.theme_system
    text_color = theme.get_text_color() if theme else BLACK

    # 危险提示（T2.9）
    if ctx.score < DANGER_CRITICAL_SCORE and ctx.ball_count() > 0:
        if (pygame.time.get_ticks() // 350) % 2 == 0:
            _text(surf, "⚠️ 积分不足，即将失去弹球！", 17, DANGER_RED,
                  (WINDOW_WIDTH // 2, WINDOW_HEIGHT - 50), center=True, bold=True)

    _text(surf, "左键放球 | H 帮助 | ESC 暂停 | M 静音", 14, text_color,
          (WINDOW_WIDTH // 2, WINDOW_HEIGHT - 22), center=True)

    if ctx.show_fps:
        _text(surf, f"FPS {int(ctx.current_fps)}", 13, NEON_GREEN,
              (WINDOW_WIDTH - 74, WINDOW_HEIGHT - 24))


# ----------------------------------------------------------------------
# Boss 血条（T3.3）
# ----------------------------------------------------------------------
def _draw_boss_bar(surf, ctx):
    boss = getattr(ctx, 'boss', None)
    if boss is None or not getattr(boss, 'alive', False):
        return

    bar_w = 400
    bar_rect = pygame.Rect((WINDOW_WIDTH - bar_w) // 2, 50, bar_w, 14)
    ratio = boss.hp / max(1, boss.max_hp)

    _text(surf, f"BOSS  {boss.hp} / {boss.max_hp}", 15, DANGER_RED,
          (WINDOW_WIDTH // 2, 38), center=True, bold=True)
    _progress_bar(surf, bar_rect, ratio, DANGER_RED, border=GOLD)

    remain = boss.remaining_seconds()
    col = DANGER_RED if remain <= 10 else UI_TEXT_DIM
    _text(surf, f"{remain}s", 13, col, (bar_rect.right + 10, bar_rect.centery - 7))


# ----------------------------------------------------------------------
# 主入口
# ----------------------------------------------------------------------
def draw_ui(ctx):
    """绘制游戏内 UI（v5.0 单参数签名）

    Args:
        ctx: GameContext 实例
    """
    surf = getattr(ctx, 'screen', None) or pygame.display.get_surface()
    if surf is None:
        return

    _draw_progress_bar(surf, ctx)
    _draw_left_panel(surf, ctx)
    _draw_combo(surf, ctx)
    _draw_active_powerups(surf, ctx)
    _draw_boss_bar(surf, ctx)
    _draw_bottom_hints(surf, ctx)


def draw_placement_preview(surf, ctx, mouse_pos, preview_ball=None):
    """放置预览（T2.7）

    原实现中玩家点击前完全不知道会放出什么球、要花多少钱，是最大的信息黑箱。
    此处实时预示球类型与价格，消除「花了高价却放出轻球」的挫败感。

    设计权衡：预示**类型与颜色**，但半径用固定值（不预示真实半径/速度），
    保留部分随机性与惊喜感。
    """
    mx, my = mouse_pos
    if mx < 0 or my < 0 or mx >= WINDOW_WIDTH or my >= WINDOW_HEIGHT:
        return
    # 避开左侧面板区域，防止视觉重叠
    if mx < 244 and my < 320:
        return

    radius = 18
    free = ctx.can_place_free()
    price = 0 if free else ctx.ball_price()
    affordable = free or ctx.score >= price
    can_place = affordable and ctx.can_add_ball()

    if preview_ball is not None:
        color = getattr(preview_ball, 'color', WHITE)
        name = _ball_name(getattr(preview_ball, 'ball_type', 'normal'))
        label = getattr(preview_ball, 'label', '')
    else:
        color = WHITE
        name = ''
        label = ''

    border = NEON_GREEN if can_place else DANGER_RED

    # 半透明幽灵球
    ghost = pygame.Surface((radius * 2 + 4,) * 2, pygame.SRCALPHA)
    pygame.draw.circle(ghost, (*color, 110 if can_place else 55),
                       (radius + 2, radius + 2), radius)
    pygame.draw.circle(ghost, (*border, 200), (radius + 2, radius + 2), radius, 2)
    if label:
        try:
            lf = FontManager.get(15, bold=True)
            lt = lf.render(label, True, (255, 255, 255, 220))
            ghost.blit(lt, lt.get_rect(center=(radius + 2, radius + 2)))
        except Exception:
            pass
    surf.blit(ghost, (mx - radius - 2, my - radius - 2))

    # 十字准星
    cross = 26
    gap = radius + 4
    for x1, y1, x2, y2 in ((mx - cross, my, mx - gap, my),
                           (mx + gap, my, mx + cross, my),
                           (mx, my - cross, mx, my - gap),
                           (mx, my + gap, mx, my + cross)):
        pygame.draw.line(surf, (*border, 150), (x1, y1), (x2, y2), 1)

    if not ctx.can_add_ball():
        ts = FontManager.render("已达球数上限", 13, DANGER_RED, bold=True)
        surf.blit(ts, ts.get_rect(center=(mx, my + cross + 14)))
        return

    # 球类型 + 价格标签（带底衬，保证任何主题下可读）
    if name:
        price_text = "免费" if free else f"{price}分"
        tag = f"{name} · {price_text}"
        ts = FontManager.render(tag, 14, border, bold=True)
        pad = 5
        bg = pygame.Surface((ts.get_width() + pad * 2, ts.get_height() + pad),
                            pygame.SRCALPHA)
        pygame.draw.rect(bg, (10, 12, 20, 200),
                         (0, 0, bg.get_width(), bg.get_height()), border_radius=5)
        tx = max(4, min(mx - bg.get_width() // 2, WINDOW_WIDTH - bg.get_width() - 4))
        ty = my + cross + 4
        if ty + bg.get_height() > WINDOW_HEIGHT - 4:
            ty = my - cross - bg.get_height() - 4
        surf.blit(bg, (tx, ty))
        surf.blit(ts, (tx + pad, ty + pad // 2))
