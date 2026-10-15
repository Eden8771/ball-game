"""
弹球游戏 v5.0 - UI菜单模块

包含帮助、结算、成就、主题、商店、设置、排行榜、统计、暂停、模式选择等界面。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- P05 修复：原 5 个界面循环**全部缺少 clock.tick(FPS)**，停留菜单时 100% CPU 空转。
  现统一走 `_run_screen()` 包装器，从根源保证每个界面都有帧率限制。
- T0.1/P03：全部改用 FontManager 缓存，不再每帧创建字体。
- B18：含 emoji 的文本改用 render_mixed()，消除方框。
- T5.3 帮助界面：原文本停留在 v3.0 数值，与 v5.0 完全脱节。现全量重写为
  **分页 Tab 结构**（基础/球种/道具/机关/模式），替代原长滚动列表。
- T5.1 新增设置界面（音量/震动/粒子密度/拖尾/FPS，实时生效并持久化）
- T5.2 新增暂停菜单（ESC）
- T4.4 新增排行榜界面
- T4.5 新增统计界面
- T4.1 新增模式选择界面
- 结算界面：展示本局数据、获得金币、个人最佳对比（原来只有一行标题）
"""

import math
import sys

import pygame

from constants import *
from ui.font_manager import FontManager

# 通用界面尺寸
_PANEL_BG = (18, 22, 34)
_PANEL_BG_LIGHT = (30, 36, 54)
_CARD_BG = (34, 40, 60)
_CARD_BG_ALT = (26, 31, 47)
# 排行榜名次配色
SILVER_WHITE = (215, 220, 230)
BRONZE = (205, 140, 90)
MEDALS = ['🥇', '🥈', '🥉']

# 模式选择「取消」哨兵。
# _run_screen 的约定是 handle 返回 None 表示「继续循环」，返回非 None 才退出，
# 因此取消动作不能直接返回 None，否则界面永远退不出去（曾导致死循环）。
# 内部用此哨兵退出，show_mode_select 在出口再转回 None 给调用方。
MODE_SELECT_CANCEL = '__mode_select_cancel__'


# ======================================================================
# 通用绘制辅助
# ======================================================================
def _txt(surf, text, size, color, pos, bold=False, center=False, mixed=None):
    """渲染文本（自动判断是否需要 emoji 混排）"""
    if mixed is None:
        mixed = any(ord(c) >= FontManager.SYMBOL_THRESHOLD for c in str(text))
    ts = (FontManager.render_mixed(text, size, color, bold) if mixed
          else FontManager.render(text, size, color, bold))
    if center:
        surf.blit(ts, ts.get_rect(center=pos))
    else:
        surf.blit(ts, pos)
    return ts


def _panel(surf, rect, bg=_PANEL_BG, border=None, alpha=235, radius=10, width=2):
    """半透明圆角面板"""
    p = pygame.Surface((max(1, rect.width), max(1, rect.height)), pygame.SRCALPHA)
    pygame.draw.rect(p, (*bg, alpha), (0, 0, rect.width, rect.height),
                     border_radius=radius)
    if border and width:
        pygame.draw.rect(p, (*border, 235), (0, 0, rect.width, rect.height),
                         width=width, border_radius=radius)
    surf.blit(p, rect.topleft)
    return rect


def _button(surf, rect, label, color, hovered=False, size=20, enabled=True):
    """绘制按钮，返回 rect 供点击检测"""
    base = color if enabled else GRAY
    fill_alpha = 150 if hovered else 70
    p = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(p, (*base, fill_alpha), (0, 0, rect.width, rect.height),
                     border_radius=8)
    pygame.draw.rect(p, (*base, 255 if hovered else 200),
                     (0, 0, rect.width, rect.height), width=3 if hovered else 2,
                     border_radius=8)
    surf.blit(p, rect.topleft)
    _txt(surf, label, size, WHITE if enabled else (150, 150, 150),
         rect.center, center=True, bold=True)
    return rect


def _progress(surf, rect, ratio, color, border=None):
    ratio = max(0.0, min(1.0, float(ratio)))
    pygame.draw.rect(surf, (16, 18, 28), rect, border_radius=4)
    if ratio > 0:
        w = max(1, int(rect.width * ratio))
        pygame.draw.rect(surf, color, (rect.x, rect.y, w, rect.height),
                         border_radius=4)
    if border:
        pygame.draw.rect(surf, border, rect, 1, border_radius=4)


def _dim(surf, alpha=170):
    """全屏压暗遮罩（用于弹窗与暂停）"""
    o = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
    o.fill((0, 0, 0, alpha))
    surf.blit(o, (0, 0))


def _title(surf, text, color=GOLD, y=34, size=42):
    _txt(surf, text, size, color, (WINDOW_WIDTH // 2, y), center=True, bold=True)


def _hint(surf, text, y=None):
    if y is None:
        y = WINDOW_HEIGHT - 22
    _txt(surf, text, 14, UI_TEXT_DIM, (WINDOW_WIDTH // 2, y), center=True)


# ======================================================================
# 通用界面循环（P05 修复的核心）
# ======================================================================
def _run_screen(screen, state, draw, handle, quit_exits=True):
    """统一界面循环

    所有界面共用此循环，确保：
    - **每帧 clock.tick(FPS)**（修复 P05：原实现所有菜单 100% CPU 空转）
    - QUIT 事件统一处理
    - handle 返回非 None 即退出并作为返回值
    """
    clock = pygame.time.Clock()
    while True:
        dt = clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if quit_exits:
                    pygame.quit()
                    sys.exit()
                return 'quit'
            result = handle(event, state, dt)
            if result is not None:
                return result
        draw(screen, state, dt)
        pygame.display.flip()


def _audio(state):
    """从 state 取音频对象（可能为 None）"""
    return state.get('audio')


def _play(state, name):
    a = state.get('audio')
    if a:
        a.play(name)


# ======================================================================
# 帮助界面（T5.3：分页 Tab 结构）
# ======================================================================
HELP_PAGES = [
    ('基础', [
        ('🎯 游戏目标', ''),
        ('', '在积分耗尽前达到目标分数即可通关。积分归零且场上无球则失败。'),
        ('🖱️ 操作方式', ''),
        ('', '鼠标左键 —— 在光标位置放置弹球（放置前会预览球种与价格）'),
        ('', 'H —— 帮助    ESC —— 暂停    M —— 静音    R —— 重开    N —— 下一关'),
        ('💰 得分来源', ''),
        ('', f'球撞墙 +6~22 分（受 {WALL_HIT_COOLDOWN_MS}ms 冷却限制，防止卡墙角刷分）'),
        ('', '球之间相撞 +20~55 分，并累积连击'),
        ('', f'撞障碍物 / 机关另有额外得分，尖刺区内部碰撞 ×{SPIKE_SCORE_MULTIPLIER}'),
        ('⏱️ 扣分压力', ''),
        ('', f'场上有球时每秒扣 {BASE_PENALTY} 分起'),
        ('', f'每 {PENALTY_GROWTH_INTERVAL // 1000} 秒增加 {PENALTY_GROWTH_STEP} 分，'
             f'最高 {PENALTY_CAP} 分/秒（有上限，永远存在翻盘可能）'),
        ('', '拾取 ❄️时间冻结 可暂停扣分'),
        ('🔥 连击系统', ''),
        ('', f'{COMBO_TIMEOUT_MS // 1000} 秒内连续碰撞累积连击，超时归零'),
        ('', '3连击×1.2 | 5连击×1.5 | 8连击×2.0 | 12连击×2.5 | 20连击×3.0'),
        ('', '连击倍率**只作用于当次得分**（v5.0 修复了原先乘在总分上的严重错误）'),
        ('', '右上角连击条显示剩余时间，音高会随连击上行'),
        ('⚽ 放球成本', ''),
        ('', f'前 {FREE_BALLS} 个球免费'),
        ('', f'之后 {BALL_PRICE_BASE} 分/个，每 {BALL_PRICE_STEP_INTERVAL} 个涨 '
             f'{BALL_PRICE_STEP} 分'),
        ('', f'积分低于 {LOW_SCORE_BALL_REMOVE_THRESHOLD} 时会随机失去一个球'),
    ]),
    ('球种', [
        ('🎱 十种弹球（按关卡逐步解锁）', ''),
        ('', '标识  名称      撞墙/碰撞   出现率   解锁   特性'),
        ('', '—    普通球    10 / 30     50%     第1关  标准弹跳'),
        ('', 'H    重球      22 / 42     12%     第1关  质量大，撞飞轻球，自身几乎不动'),
        ('', 'L    轻球      6 / 20      13%     第1关  速度快，碰撞频繁'),
        ('', 'B    炸弹球    15 / 45     6%      第1关  碰撞爆炸，清除附近 3 球各 +35'),
        ('', 'M    磁铁球    12 / 35     4%      第2关  吸引周围球体，利于维持连击'),
        ('', 'R    彩虹球    18 / 55     2%      第3关  高分且持续变色'),
        ('', 'S    分裂球    8 / 28      5%      第3关  碰撞后分裂为 2 个子球（子球不再分裂）'),
        ('', 'F    冰冻球    12 / 32     3%      第4关  减速周围球，被减速球得分 ×1.3'),
        ('', 'E    闪电球    14 / 38     3%      第5关  向最近 3 球链式跳电，每跳 +18'),
        ('', 'G    幽灵球    20 / 50     2%      第6关  穿墙不反弹，高分但轨迹难预测'),
        ('⚖️ 质量物理（v5.0 新增）', ''),
        ('', '碰撞按质量（半径²）交换动量：重球撞轻球 → 轻球被高速弹开'),
        ('', '轻球适合堆碰撞频率，重球适合作为「撞球」使用'),
        ('🧲 分裂与上限', ''),
        ('', f'场上球数上限 {MAX_BALLS_ON_FIELD} 个，分裂球不会导致失控'),
    ]),
    ('道具', [
        ('🎁 九种道具（v5.0 全部真实生效）', ''),
        ('', f'球间碰撞有 {int(POWERUP_DROP_CHANCE * 100)}% 概率掉落，'
             f'存在 {POWERUP_LIFETIME_MS // 1000} 秒，球碰到即拾取'),
        ('', ''),
        ('❄️ 时间冻结（常见）', ''),
        ('', '暂停扣分 5 秒 —— 危急时刻的救命道具'),
        ('💰 积分加倍（常见）', ''),
        ('', f'接下来 {DOUBLE_SCORE_USES} 次得分 ×{DOUBLE_SCORE_MULTIPLIER}，'
             '撞墙与碰撞**共用同一额度**'),
        ('🛡️ 保护罩（常见）', ''),
        ('', '10 秒内不会因低分失去球（v5.0 修复了原先永久生效的错误）'),
        ('⚡ 速度爆发（普通）', ''),
        ('', f'所有球速度 ×{SPEED_BOOST_MULTIPLIER} 持续 8 秒，结束后精确还原'),
        ('🧲 强力磁铁（普通）', ''),
        ('', '所有球轻微互吸 12 秒，配合连击极强'),
        ('💣 超级炸弹（稀有）', ''),
        ('', f'立即清除最慢的 {SUPER_BOMB_VICTIM_COUNT} 个球，每个 +{SUPER_BOMB_SCORE_EACH} 分'),
        ('🌈 彩虹雨（史诗）', ''),
        ('', f'接下来 {RAINBOW_RAIN_CHARGES} 个球免费且必为彩虹球'),
        ('⏰ 时间倒流（史诗）', ''),
        ('', f'恢复最近失去的 {TIME_REWIND_BALL_COUNT} 个球'),
        ('🎯 精准打击（传说）', ''),
        ('', f'下一次球间碰撞得分 ×{int(PRECISION_STRIKE_MULTIPLIER)}，'
             '可与积分加倍叠加至 ×7.5'),
        ('✨ 稀有度颜色', ''),
        ('', '白=常见  青=普通  金=稀有  紫=史诗  橙=传说'),
    ]),
    ('机关', [
        ('🚧 移动挡板', ''),
        ('', '第 2 关起出现，数量随关卡增长（最多 6 个），碰撞 +12 分'),
        ('⚡ 加速带（第2关起）', ''),
        ('', f'球经过时速度 ×{BOOST_SPEED_MULTIPLIER}，该次得分 ×{BOOST_SCORE_MULTIPLIER}'),
        ('🌀 传送门（第3关起）', ''),
        ('', '蓝橙成对出现，球进入一个从另一个射出，保留速率与方向'),
        ('🧱 易碎砖块（第4关起）', ''),
        ('', f'需撞击 {BRICK_HP} 次碎裂：每次 +{BRICK_HIT_SCORE}，'
             f'碎裂 +{BRICK_BREAK_SCORE} 且 {int(BRICK_DROP_CHANCE * 100)}% 掉道具'),
        ('⭕ 计分环（第5关起）', ''),
        ('', f'球穿过 +{SCORE_RING_VALUE} 分，每 {SCORE_RING_MOVE_INTERVAL_MS // 1000} 秒随机换位'),
        ('⚠️ 尖刺区（第6关起）', ''),
        ('', f'**边缘尖刺触之即毁球（风险）**，但区域内碰撞得分 ×{SPIKE_SCORE_MULTIPLIER}（收益）'),
        ('', '高风险高回报，适合在连击高峰期主动利用'),
        ('👹 BOSS 挡板（每5关）', ''),
        ('', f'第 {BOSS_MIN_LEVEL}、10、15… 关出现，血量 = {BOSS_HP_BASE} + 关卡×{BOSS_HP_PER_LEVEL}'),
        ('', f'每次球碰撞 -1 HP 并 +{BOSS_HIT_SCORE} 分；血量每降 25% 发射干扰球'),
        ('', '血量越低移动越快（残血狂暴）'),
        ('', f'{BOSS_TIMEOUT_MS // 1000} 秒内未击破则逃逸并扣 {BOSS_TIMEOUT_PENALTY} 分'),
        ('', f'击破奖励 关卡×{BOSS_REWARD_LEVEL_MULT} 分 + 必掉 2 个稀有以上道具'),
    ]),
    ('模式', [
        ('🎮 四种游戏模式', ''),
        ('🏁 闯关模式', ''),
        ('', f'目标分 = {TARGET_BASE} + (关卡-1)×{TARGET_STEP}'),
        ('', '含机关、Boss、主题解锁，是主要玩法'),
        ('♾️ 无尽模式', ''),
        ('', f'无目标分，扣分从 {ENDLESS_BASE_PENALTY}/秒起每 '
             f'{ENDLESS_GROWTH_INTERVAL // 1000} 秒 +{ENDLESS_GROWTH_STEP} 且**无上限**'),
        ('', f'全类型得分 ×{ENDLESS_SCORE_MULTIPLIER}，比谁坚持得久'),
        ('⏱️ 限时冲刺', ''),
        ('', f'{TIMED_MODE_DURATION_MS // 1000} 秒内尽可能高分，**无扣分**'),
        ('', f'球价固定 {TIMED_BALL_PRICE} 分不递增，道具掉落 ×{int(TIMED_POWERUP_DROP_MULT)}'),
        ('', f'连击超时收紧至 {COMBO_TIMEOUT_TIMED_MS // 1000 / 10:.1f} 秒，操作要求更高'),
        ('', f'最后 {TIMED_FEVER_LAST_MS // 1000} 秒进入 FEVER TIME，全得分 ×{int(TIMED_FEVER_MULTIPLIER)}'),
        ('🧘 禅模式', ''),
        ('', '无扣分、无尖刺、无失败，纯粹放松观察弹球'),
        ('🏆 成就与商店', ''),
        ('', '20 个成就提供长期目标，解锁即发放积分奖励'),
        ('', f'通关获得金币（每 {COIN_PER_SCORE} 分 = 1 金币），商店 5 项升级永久生效'),
    ]),
]


def show_help_screen(screen, audio=None, page=0):
    """显示帮助界面（分页 Tab）"""
    state = {
        'page': max(0, min(page, len(HELP_PAGES) - 1)),
        'scroll': 0,
        'audio': audio,
        'hover': None,
    }

    tab_h = 40
    tab_y = 76
    content_y = tab_y + tab_h + 12
    content_h = WINDOW_HEIGHT - content_y - 46

    def tab_rect(i):
        n = len(HELP_PAGES)
        total_w = WINDOW_WIDTH - 120
        w = total_w // n
        return pygame.Rect(60 + i * w, tab_y, w - 6, tab_h)

    def content_lines(st):
        return HELP_PAGES[st['page']][1]

    def max_scroll(st):
        n = len(content_lines(st))
        total = n * 26 + 40
        return max(0, total - content_h)

    def draw(surf, st, dt):
        surf.fill((16, 20, 32))
        _title(surf, '游戏帮助', GOLD, y=38)

        # Tab 栏
        for i, (name, _) in enumerate(HELP_PAGES):
            r = tab_rect(i)
            active = (i == st['page'])
            hov = (st['hover'] == ('tab', i))
            col = GOLD if active else (CYAN if hov else UI_BORDER)
            _button(surf, r, name, col, hovered=hov or active, size=19)

        # 内容面板
        panel = pygame.Rect(50, content_y, WINDOW_WIDTH - 100, content_h)
        _panel(surf, panel, bg=_PANEL_BG_LIGHT, border=UI_BORDER)

        old_clip = surf.get_clip()
        surf.set_clip(panel)
        y = panel.y + 14 - st['scroll']
        for head, body in content_lines(st):
            if panel.y - 30 <= y <= panel.bottom + 10:
                if head:
                    _txt(surf, head, 20, CYAN, (panel.x + 18, y), bold=True)
                if body:
                    _txt(surf, body, 16, (225, 228, 238), (panel.x + 30, y + (24 if head else 0)))
            y += 26
        surf.set_clip(old_clip)

        # 滚动条
        ms = max_scroll(st)
        if ms > 0:
            sb = pygame.Rect(panel.right - 12, panel.y + 4, 7, panel.height - 8)
            pygame.draw.rect(surf, (60, 66, 88), sb, border_radius=3)
            sh = max(30, int(sb.height * panel.height / (ms + panel.height)))
            sy = sb.y + int((st['scroll'] / ms) * (sb.height - sh))
            pygame.draw.rect(surf, GOLD, (sb.x, sy, sb.width, sh), border_radius=3)

        _hint(surf, '滚轮/↑↓ 滚动 | 点击标签切换分页 | ESC 或 H 返回')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_h):
                _play(st, 'ui_back')
                return 'close'
            if event.key in (pygame.K_UP, pygame.K_w):
                st['scroll'] = max(0, st['scroll'] - 26)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                st['scroll'] = min(max_scroll(st), st['scroll'] + 26)
            elif event.key == pygame.K_LEFT or event.key == pygame.K_a:
                st['page'] = (st['page'] - 1) % len(HELP_PAGES)
                st['scroll'] = 0
                _play(st, 'ui_move')
            elif event.key == pygame.K_RIGHT or event.key == pygame.K_d:
                st['page'] = (st['page'] + 1) % len(HELP_PAGES)
                st['scroll'] = 0
                _play(st, 'ui_move')
            elif event.key == pygame.K_PAGEUP:
                st['scroll'] = max(0, st['scroll'] - content_h)
            elif event.key == pygame.K_PAGEDOWN:
                st['scroll'] = min(max_scroll(st), st['scroll'] + content_h)

        elif event.type == pygame.MOUSEWHEEL:
            st['scroll'] = max(0, min(max_scroll(st), st['scroll'] - event.y * 26))

        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            for i in range(len(HELP_PAGES)):
                if tab_rect(i).collidepoint(event.pos):
                    st['hover'] = ('tab', i)

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for i in range(len(HELP_PAGES)):
                    if tab_rect(i).collidepoint(event.pos):
                        if st['page'] != i:
                            st['page'] = i
                            st['scroll'] = 0
                            _play(st, 'ui_select')
                        return None
            elif event.button == 4:
                st['scroll'] = max(0, st['scroll'] - 26)
            elif event.button == 5:
                st['scroll'] = min(max_scroll(st), st['scroll'] + 26)
        return None

    return _run_screen(screen, state, draw, handle)


# ======================================================================
# 暂停菜单（T5.2）
# ======================================================================
def show_pause_screen(screen, audio=None):
    """暂停菜单

    Returns: 'resume' | 'restart' | 'settings' | 'menu' | 'quit'
    """
    items = [('resume', '继续游戏', GREEN),
             ('restart', '重新开始本局', CYAN),
             ('settings', '设置', GOLD),
             ('menu', '返回主菜单', ORANGE)]
    bw, bh = 280, 48
    x0 = WINDOW_WIDTH // 2 - bw // 2
    y0 = 210
    state = {'audio': audio, 'hover': None, 'items': items}

    def item_rect(i):
        return pygame.Rect(x0, y0 + i * (bh + 12), bw, bh)

    def draw(surf, st, dt):
        _dim(surf, 185)
        _panel(surf, pygame.Rect(WINDOW_WIDTH // 2 - 190, 130, 380,
                                 y0 - 130 + len(items) * (bh + 12) + 40),
               bg=_PANEL_BG, border=UI_BORDER)
        _txt(surf, '⏸ 已暂停', 38, GOLD, (WINDOW_WIDTH // 2, 170),
             center=True, bold=True)
        _txt(surf, '游戏时间与扣分均已停止', 15, UI_TEXT_DIM,
             (WINDOW_WIDTH // 2, 200), center=True)
        for i, (_, label, color) in enumerate(items):
            hov = (st['hover'] == i)
            _button(surf, item_rect(i), label, color, hovered=hov, size=21)
        _hint(surf, 'ESC 继续 | ↑↓ 选择 | Enter 确认')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or event.key == pygame.K_p:
                _play(st, 'ui_back')
                return 'resume'
            if event.key == pygame.K_RETURN or event.key == pygame.K_SPACE:
                _play(st, 'ui_select')
                return 'resume'
            if event.key == pygame.K_m:
                a = st.get('audio')
                if a:
                    a.toggle()
        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            for i in range(len(items)):
                if item_rect(i).collidepoint(event.pos):
                    st['hover'] = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (key, _, _) in enumerate(items):
                if item_rect(i).collidepoint(event.pos):
                    _play(st, 'ui_select')
                    return key
        return None

    return _run_screen(screen, state, draw, handle, quit_exits=False)


# ======================================================================
# 结算界面
# ======================================================================
def show_result_screen(screen, ctx, won, coins_earned=0, new_rank=-1,
                       personal_best=0, audio=None):
    """通关 / 失败 / 时间到 结算界面

    Returns: 'restart' | 'next' | 'menu'
    """
    stats = ctx.stats
    elapsed = int(ctx.elapsed_ms / 1000)
    broke = personal_best > 0 and ctx.score > personal_best

    if won:
        title, tcolor = '🎉 恭喜通关！', GOLD
        sub = f'第 {ctx.level} 关完成'
    elif ctx.mode == 'timed':
        title, tcolor = '⏱️ 时间到', CYAN
        sub = '限时冲刺结束'
    else:
        title, tcolor = '💥 游戏失败', DANGER_RED
        sub = '所有弹球都已消失'

    buttons = []
    buttons.append(('restart', '重新开始 (R)', GREEN))
    if won and ctx.mode == 'level':
        buttons.append(('next', '下一关 (N)', BLUE))
    buttons.append(('menu', '返回主菜单 (ESC)', ORANGE))

    bw, bh = 250, 46
    y0 = 400
    state = {'audio': audio, 'hover': None, 't': 0}

    def btn_rect(i):
        n = len(buttons)
        total = n * bw + (n - 1) * 14
        x = WINDOW_WIDTH // 2 - total // 2
        return pygame.Rect(x + i * (bw + 14), y0, bw, bh)

    def draw(surf, st, dt):
        st['t'] += dt
        surf.fill((14, 17, 28))

        # 背景装饰：缓慢上浮的粒子感
        for i in range(18):
            px = (i * 97 + int(st['t'] * 0.01) * (i % 3 + 1)) % WINDOW_WIDTH
            py = (WINDOW_HEIGHT - ((st['t'] * 0.02 * (1 + i % 3)) + i * 61) % WINDOW_HEIGHT)
            pygame.draw.circle(surf, (40, 48, 74), (int(px), int(py)), 2 + i % 3)

        _txt(surf, title, 46, tcolor, (WINDOW_WIDTH // 2, 76), center=True, bold=True)
        _txt(surf, sub, 19, UI_TEXT_DIM, (WINDOW_WIDTH // 2, 112), center=True)

        # 分数
        _txt(surf, f'{ctx.score}', 62, WHITE, (WINDOW_WIDTH // 2, 168),
             center=True, bold=True)
        _txt(surf, '最终积分', 15, UI_TEXT_DIM, (WINDOW_WIDTH // 2, 206), center=True)

        if broke:
            _txt(surf, f'🏆 新纪录！原最佳 {personal_best}', 20, GOLD,
                 (WINDOW_WIDTH // 2, 232), center=True, bold=True)
        elif personal_best:
            _txt(surf, f'个人最佳 {personal_best}', 16, UI_TEXT_DIM,
                 (WINDOW_WIDTH // 2, 232), center=True)

        if new_rank > 0:
            _txt(surf, f'排行榜第 {new_rank} 名', 17, NEON_GREEN,
                 (WINDOW_WIDTH // 2, 256), center=True)

        # 数据面板
        panel = pygame.Rect(110, 276, WINDOW_WIDTH - 220, 108)
        _panel(surf, panel, bg=_PANEL_BG_LIGHT, border=UI_BORDER)

        rows = [
            ('最高连击', f'{stats.max_combo}'),
            ('球间碰撞', f'{stats.total_collisions}'),
            ('收集道具', f'{stats.powerups_collected}'),
            ('放置弹球', f'{stats.balls_placed}'),
            ('用时', f'{elapsed // 60:02d}:{elapsed % 60:02d}'),
            ('单次最高', f'{stats.highest_single_score}'),
        ]
        col_w = panel.width // 3
        for i, (k, v) in enumerate(rows):
            cx = panel.x + (i % 3) * col_w + col_w // 2
            cy = panel.y + 26 + (i // 3) * 50
            _txt(surf, v, 22, WHITE, (cx, cy), center=True, bold=True)
            _txt(surf, k, 13, UI_TEXT_DIM, (cx, cy + 20), center=True)

        # 金币
        if coins_earned > 0:
            _txt(surf, f'💰 获得 {coins_earned} 金币', 21, GOLD,
                 (WINDOW_WIDTH // 2, y0 - 22), center=True, bold=True)

        for i, (_, label, color) in enumerate(buttons):
            _button(surf, btn_rect(i), label, color, hovered=(st['hover'] == i), size=18)

        _hint(surf, '点击按钮或按对应快捷键继续')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                _play(st, 'ui_select')
                return 'restart'
            if event.key == pygame.K_n and won and ctx.mode == 'level':
                _play(st, 'ui_select')
                return 'next'
            if event.key == pygame.K_ESCAPE:
                _play(st, 'ui_back')
                return 'menu'
        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            for i in range(len(buttons)):
                if btn_rect(i).collidepoint(event.pos):
                    st['hover'] = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (key, _, _) in enumerate(buttons):
                if btn_rect(i).collidepoint(event.pos):
                    _play(st, 'ui_select')
                    return key
        return None

    return _run_screen(screen, state, draw, handle, quit_exits=False)


# ======================================================================
# 可滚动卡片列表（成就/商店/排行榜/统计 共用）
# ======================================================================
def _card_list_screen(screen, title_text, title_color, cards, audio=None,
                      on_click=None, hint_text='ESC 返回',
                      header=None, card_h=76, card_gap=8):
    """通用可滚动卡片列表界面

    Args:
        cards: list of dict {title, subtitle, right, right_color, color,
                             ratio(可选), badge(可选)}
        on_click: fn(index) -> None
    """
    top = 108 if header is None else 150
    bottom_margin = 46
    view_h = WINDOW_HEIGHT - top - bottom_margin
    state = {'scroll': 0.0, 'audio': audio, 'hover': None}

    total_h = len(cards) * (card_h + card_gap)
    max_scroll = max(0, total_h - view_h)

    def card_rect(i):
        return pygame.Rect(56, top + i * (card_h + card_gap) - int(state['scroll']),
                           WINDOW_WIDTH - 112, card_h)

    def draw(surf, st, dt):
        surf.fill((15, 18, 30))
        _title(surf, title_text, title_color, y=36)
        if header:
            _txt(surf, header, 18, WHITE, (WINDOW_WIDTH // 2, 80), center=True)

        # 列表背景
        _panel(surf, pygame.Rect(48, top - 6, WINDOW_WIDTH - 96, view_h + 12),
               bg=_PANEL_BG_LIGHT, border=UI_BORDER)

        old = surf.get_clip()
        surf.set_clip(pygame.Rect(50, top - 4, WINDOW_WIDTH - 100, view_h + 8))

        for i, c in enumerate(cards):
            r = card_rect(i)
            if r.bottom < top - 10 or r.top > top + view_h + 10:
                continue
            base = c.get('color') or (_CARD_BG if i % 2 == 0 else _CARD_BG_ALT)
            border = c.get('border') or UI_BORDER
            _panel(surf, r, bg=base, border=border, alpha=255, radius=8,
                   width=3 if st['hover'] == i else 2)

            _txt(surf, c['title'], 20, c.get('title_color', WHITE),
                 (r.x + 16, r.y + 10), bold=True)
            if c.get('subtitle'):
                _txt(surf, c['subtitle'], 14, UI_TEXT_DIM, (r.x + 16, r.y + 38))
            if c.get('right'):
                _txt(surf, c['right'], 17, c.get('right_color', GOLD),
                     (r.right - 16, r.y + 12))
            if c.get('right2'):
                _txt(surf, c['right2'], 13, c.get('right2_color', UI_TEXT_DIM),
                     (r.right - 16, r.y + 40))
            if c.get('ratio') is not None:
                _progress(surf, pygame.Rect(r.x + 16, r.bottom - 16, r.width - 32, 6),
                          c['ratio'], c.get('ratio_color', CYAN))
            if c.get('badge'):
                bw = 62
                _panel(surf, pygame.Rect(r.right - bw - 12, r.y + 8, bw, 20),
                       bg=c.get('badge_color', NEON_GREEN), alpha=210, radius=5, width=0)
                _txt(surf, c['badge'], 12, (10, 14, 20),
                     (r.right - bw // 2 - 12, r.y + 18), center=True, bold=True)

        surf.set_clip(old)

        # 滚动条
        if max_scroll > 0:
            sb = pygame.Rect(WINDOW_WIDTH - 40, top, 8, view_h)
            pygame.draw.rect(surf, (60, 66, 88), sb, border_radius=4)
            sh = max(28, int(view_h * view_h / max(1, total_h)))
            sy = sb.y + int((st['scroll'] / max_scroll) * (sb.height - sh))
            pygame.draw.rect(surf, title_color, (sb.x, sy, sb.width, sh), border_radius=4)

        _hint(surf, hint_text)

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                _play(st, 'ui_back')
                return 'close'
            if event.key in (pygame.K_UP, pygame.K_w):
                st['scroll'] = max(0, st['scroll'] - (card_h + card_gap))
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                st['scroll'] = min(max_scroll, st['scroll'] + (card_h + card_gap))
            elif event.key == pygame.K_PAGEUP:
                st['scroll'] = max(0, st['scroll'] - view_h)
            elif event.key == pygame.K_PAGEDOWN:
                st['scroll'] = min(max_scroll, st['scroll'] + view_h)
            elif event.key == pygame.K_HOME:
                st['scroll'] = 0
            elif event.key == pygame.K_END:
                st['scroll'] = max_scroll
        elif event.type == pygame.MOUSEWHEEL:
            st['scroll'] = max(0.0, min(float(max_scroll),
                                        st['scroll'] - event.y * 34))
        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            if on_click:
                for i in range(len(cards)):
                    if card_rect(i).collidepoint(event.pos):
                        st['hover'] = i
                        break
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 4:
                st['scroll'] = max(0, st['scroll'] - 34)
            elif event.button == 5:
                st['scroll'] = min(max_scroll, st['scroll'] + 34)
            elif event.button == 1 and on_click:
                for i in range(len(cards)):
                    if card_rect(i).collidepoint(event.pos):
                        on_click(i)
                        break
        return None

    return _run_screen(screen, state, draw, handle)


# ======================================================================
# 成就界面
# ======================================================================
def show_achievements_screen(screen, achievement_system, save_system=None, audio=None):
    """显示成就列表（含进度条与奖励）"""
    achs = achievement_system.get_achievement_list()
    rate = achievement_system.get_completion_rate()
    unlocked_n = sum(1 for a in achs.values() if a['unlocked'])

    cards = []
    # 已解锁优先展示
    ordered = sorted(achs.items(), key=lambda kv: (not kv[1]['unlocked'], kv[0]))
    for ach_id, a in ordered:
        unlocked = a['unlocked']
        ratio = achievement_system.get_progress(ach_id)
        cards.append({
            'title': f"{a['icon']} {a['name']}",
            'subtitle': a['description'],
            'title_color': GOLD if unlocked else (200, 205, 220),
            'color': (38, 56, 40) if unlocked else None,
            'border': NEON_GREEN if unlocked else UI_BORDER,
            'right': '✓ 已解锁' if unlocked else f"{int(ratio * 100)}%",
            'right_color': NEON_GREEN if unlocked else UI_TEXT_DIM,
            'right2': f"奖励 +{a['reward']} 分" if a.get('reward') else '无积分奖励',
            'right2_color': GOLD if a.get('reward') else UI_TEXT_DIM,
            'ratio': None if unlocked else ratio,
            'ratio_color': CYAN,
            'badge': a.get('tier'),
            'badge_color': UI_BORDER,
        })

    header = f'已解锁 {unlocked_n} / {len(achs)}    完成度 {rate:.1f}%'
    return _card_list_screen(screen, '🏆 成就', GOLD, cards, audio=audio,
                             header=header,
                             hint_text='ESC 返回 | ↑↓/滚轮 滚动')


# ======================================================================
# 主题界面
# ======================================================================
def show_themes_screen(screen, theme_system, audio=None):
    """主题选择（点击切换，即时持久化）"""
    themes = theme_system.get_all_themes()
    state_msg = {'text': '', 'color': NEON_GREEN}

    def build_cards():
        cards = []
        for tid, t in themes.items():
            unlocked = t['unlocked']
            current = (tid == theme_system.current_theme)
            if current:
                border, badge = GOLD, '使用中'
                badge_color = GOLD
            elif unlocked:
                border, badge = NEON_GREEN, '点击切换'
                badge_color = NEON_GREEN
            else:
                border, badge = UI_BORDER, f'🔒 第{t["unlock_condition"]}关解锁'
                badge_color = UI_BORDER
            cards.append({
                'title': t['name'],
                'subtitle': t['description'],
                'title_color': WHITE if unlocked else (140, 145, 160),
                'border': border,
                'right': '',
                'badge': badge,
                'badge_color': badge_color,
                '_id': tid,
                '_unlocked': unlocked,
            })
        return cards

    cards = build_cards()

    def on_click(i):
        c = cards[i]
        if not c['_unlocked']:
            state_msg['text'] = '该主题尚未解锁'
            state_msg['color'] = DANGER_RED
            if audio:
                audio.play('deny')
            return
        if theme_system.switch_theme(c['_id']):
            state_msg['text'] = f"已切换为 {themes[c['_id']]['name']}"
            state_msg['color'] = NEON_GREEN
            if audio:
                audio.play('ui_select')
            for cc in cards:
                cc['border'] = UI_BORDER
                cc['badge_color'] = UI_BORDER
            cards[i]['border'] = GOLD
            cards[i]['badge'] = '使用中'
            cards[i]['badge_color'] = GOLD

    header = f"当前主题：{theme_system.get_theme_name()}"
    r = _card_list_screen(screen, '🎨 主题', CYAN, cards, audio=audio,
                          on_click=on_click, header=header,
                          hint_text='ESC 返回 | 点击已解锁主题切换', card_h=84)
    return r


# ======================================================================
# 商店界面
# ======================================================================
def show_shop_screen(screen, shop_system, audio=None):
    """商店（点击购买，即时生效并持久化）"""
    items = shop_system.get_shop_items_list()
    msg = {'text': '', 'color': NEON_GREEN}

    def build_cards():
        cards = []
        coins = shop_system.get_coins()
        for iid, it in items.items():
            bought = it['purchased']
            afford = coins >= it['price']
            if bought:
                border, badge, badge_color = NEON_GREEN, '已拥有', NEON_GREEN
                right, right_color = '✓', NEON_GREEN
            elif afford:
                border, badge, badge_color = GOLD, '点击购买', GOLD
                right, right_color = f"💰 {it['price']}", GOLD
            else:
                border, badge, badge_color = UI_BORDER, '金币不足', DANGER_RED
                right, right_color = f"💰 {it['price']}", DANGER_RED
            cards.append({
                'title': it['name'],
                'subtitle': it['description'],
                'title_color': WHITE if not bought else (190, 220, 190),
                'border': border,
                'right': right,
                'right_color': right_color,
                'badge': badge,
                'badge_color': badge_color,
                '_id': iid,
            })
        return cards

    cards = build_cards()

    def on_click(i):
        iid = cards[i]['_id']
        ok, text = shop_system.purchase_item(iid)
        msg['text'] = text
        msg['color'] = NEON_GREEN if ok else DANGER_RED
        if audio:
            audio.play('coin' if ok else 'deny')
        cards[:] = build_cards()

    header = f"💰 金币：{shop_system.get_coins()}      （通关获得，每 {COIN_PER_SCORE} 分 = 1 金币）"
    _card_list_screen(screen, '🛒 商店', GOLD, cards, audio=audio,
                      on_click=on_click, header=header,
                      hint_text='ESC 返回 | 点击商品购买 | 升级下一局立即生效',
                      card_h=80)
    return msg['text']


# ======================================================================
# 设置界面（T5.1）
# ======================================================================
SETTINGS_ITEMS = [
    ('audio_enabled', '音效', 'bool', '开启后碰撞/连击/道具均有音效反馈'),
    ('audio_volume', '音量', 'volume', '主音量大小'),
    ('screen_shake', '屏幕震动', 'bool', '爆炸与高连击时画面震动（易晕眩者可关闭）'),
    ('particle_density', '粒子密度', 'cycle', '低配机器可调低以提升帧率'),
    ('ball_trail', '球体拖尾', 'bool', '高速球拖出残影'),
    ('show_fps', '显示 FPS', 'bool', '左下角显示实时帧率'),
]


def show_settings_screen(screen, save_system, audio=None, on_apply=None):
    """设置界面（实时生效并持久化）"""
    settings = save_system.get_settings()

    def build_cards():
        cards = []
        for key, label, kind, desc in SETTINGS_ITEMS:
            val = settings.get(key)
            if kind == 'bool':
                right = '开启' if val else '关闭'
                rcolor = NEON_GREEN if val else UI_TEXT_DIM
            elif kind == 'volume':
                right = f'{int(float(val) * 100)}%'
                rcolor = CYAN
            else:
                right = {'low': '低', 'medium': '中', 'high': '高'}.get(val, str(val))
                rcolor = ORANGE
            cards.append({
                'title': label,
                'subtitle': desc,
                'border': CYAN,
                'right': right,
                'right_color': rcolor,
                'ratio': float(val) if kind == 'volume' else None,
                'ratio_color': CYAN,
                'badge': '点击切换',
                'badge_color': UI_BORDER,
                '_key': key,
                '_kind': kind,
            })
        return cards

    cards = build_cards()

    def apply():
        save_system.update_settings(settings)
        if audio:
            audio.set_enabled(bool(settings.get('audio_enabled', True)))
            audio.set_volume(float(settings.get('audio_volume', AUDIO_DEFAULT_VOLUME)))
        from models.particle import set_density_scale
        set_density_scale(PARTICLE_DENSITY_PRESETS.get(
            settings.get('particle_density', 'high'), 1.0))
        if on_apply:
            on_apply(settings)

    def on_click(i):
        c = cards[i]
        key, kind = c['_key'], c['_kind']
        if kind == 'bool':
            settings[key] = not bool(settings.get(key))
        elif kind == 'volume':
            v = float(settings.get(key, AUDIO_DEFAULT_VOLUME)) + 0.1
            settings[key] = 0.0 if v > 1.0001 else round(min(1.0, v), 2)
        else:
            order = ['low', 'medium', 'high']
            cur = settings.get(key, 'high')
            settings[key] = order[(order.index(cur) + 1) % 3] if cur in order else 'high'
        apply()
        cards[:] = build_cards()
        if audio:
            audio.play('ui_select')

    _card_list_screen(screen, '⚙️ 设置', CYAN, cards, audio=audio,
                      on_click=on_click,
                      header=f'存档位置：{save_system.get_save_path()}',
                      hint_text='ESC 返回 | 点击选项切换 | 改动立即生效并保存',
                      card_h=78)
    return settings


# ======================================================================
# 排行榜界面（T4.4）
# ======================================================================
MODE_LABELS = {
    'level': ('闯关模式', '关卡'),
    'endless': ('无尽模式', '生存'),
    'timed': ('限时冲刺', '—'),
    'zen': ('禅模式', '时长'),
}


def _leaderboard_cards(save_system, mode):
    """构建指定模式的排行榜卡片数据"""
    board = save_system.get_leaderboard(mode)
    label, extra_key = MODE_LABELS[mode]
    if not board:
        return [{'title': '暂无记录', 'subtitle': f'去玩一局 {label} 吧',
                 'border': UI_BORDER, 'ratio': None}]

    cards = []
    top = board[0].get('score', 1) or 1
    for i, e in enumerate(board):
        extra = ''
        if extra_key == '关卡' and e.get('level'):
            extra = f"第 {e['level']} 关"
        elif extra_key in ('生存', '时长') and e.get('duration_ms'):
            s = int(e['duration_ms'] / 1000)
            prefix = '生存 ' if extra_key == '生存' else ''
            extra = f'{prefix}{s // 60:02d}:{s % 60:02d}'

        rank_label = MEDALS[i] if i < len(MEDALS) else f'#{i + 1}'
        title_color = (GOLD if i == 0 else SILVER_WHITE if i == 1
                       else BRONZE if i == 2 else WHITE)
        subtitle = f'{extra}    {e.get("date", "")}' if extra else e.get('date', '')
        cards.append({
            'title': f'{rank_label}  {e.get("score", 0):,} 分',
            'subtitle': subtitle,
            'title_color': title_color,
            'border': GOLD if i == 0 else UI_BORDER,
            'ratio': e.get('score', 0) / top,
            'ratio_color': GOLD if i < 3 else CYAN,
        })
    return cards


def show_leaderboard_screen(screen, save_system, audio=None):
    """排行榜（4 模式 Top 10，支持 ← → 与点击标签切换）"""
    modes = list(MODE_LABELS.keys())
    tab_w = (WINDOW_WIDTH - 140) // len(modes)
    list_top = 148
    view_h = WINDOW_HEIGHT - list_top - 46
    card_h, gap = 56, 6

    def tab_rect(i):
        return pygame.Rect(70 + i * tab_w, 104, tab_w - 6, 32)

    state = {'mode': 'level', 'scroll': 0.0, 'audio': audio,
             'cards': _leaderboard_cards(save_system, 'level')}

    def switch_mode(st, mode):
        st['mode'] = mode
        st['scroll'] = 0.0
        st['cards'] = _leaderboard_cards(save_system, mode)

    def draw(surf, st, dt):
        surf.fill((15, 18, 30))
        _title(surf, '🏅 排行榜', GOLD, y=36)
        _txt(surf, f'当前榜单：{MODE_LABELS[st["mode"]][0]}', 19, WHITE,
             (WINDOW_WIDTH // 2, 78), center=True)

        for i, m in enumerate(modes):
            active = (m == st['mode'])
            _button(surf, tab_rect(i), MODE_LABELS[m][0],
                    GOLD if active else UI_BORDER, hovered=active, size=15)

        _panel(surf, pygame.Rect(48, list_top - 6, WINDOW_WIDTH - 96, view_h + 12),
               bg=_PANEL_BG_LIGHT, border=UI_BORDER)

        cards = st['cards']
        total_h = len(cards) * (card_h + gap)
        max_scroll = max(0, total_h - view_h)
        st['scroll'] = max(0.0, min(float(max_scroll), st['scroll']))

        old = surf.get_clip()
        surf.set_clip(pygame.Rect(50, list_top - 4, WINDOW_WIDTH - 100, view_h + 8))
        for i, c in enumerate(cards):
            r = pygame.Rect(56, list_top + i * (card_h + gap) - int(st['scroll']),
                            WINDOW_WIDTH - 112, card_h)
            if r.bottom < list_top - 10 or r.top > list_top + view_h + 10:
                continue
            _panel(surf, r, bg=(_CARD_BG if i % 2 == 0 else _CARD_BG_ALT),
                   border=c.get('border', UI_BORDER), alpha=255, radius=8)
            _txt(surf, c['title'], 19, c.get('title_color', WHITE),
                 (r.x + 16, r.y + 8), bold=True)
            if c.get('subtitle'):
                _txt(surf, c['subtitle'], 13, UI_TEXT_DIM, (r.x + 16, r.y + 33))
            if c.get('ratio') is not None:
                _progress(surf, pygame.Rect(r.right - 190, r.y + 24, 170, 7),
                          c['ratio'], c.get('ratio_color', CYAN))
        surf.set_clip(old)

        if max_scroll > 0:
            sb = pygame.Rect(WINDOW_WIDTH - 40, list_top, 8, view_h)
            pygame.draw.rect(surf, (60, 66, 88), sb, border_radius=4)
            sh = max(28, int(view_h * view_h / max(1, total_h)))
            sy = sb.y + int((st['scroll'] / max_scroll) * (sb.height - sh))
            pygame.draw.rect(surf, GOLD, (sb.x, sy, sb.width, sh), border_radius=4)

        _hint(surf, 'ESC 返回 | ← → 或点击标签切换模式 | 滚轮滚动')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                _play(st, 'ui_back')
                return 'close'
            idx = modes.index(st['mode'])
            if event.key in (pygame.K_LEFT, pygame.K_a):
                switch_mode(st, modes[(idx - 1) % len(modes)])
                _play(st, 'ui_move')
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                switch_mode(st, modes[(idx + 1) % len(modes)])
                _play(st, 'ui_move')
            elif event.key in (pygame.K_UP, pygame.K_w):
                st['scroll'] = max(0.0, st['scroll'] - (card_h + gap))
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                st['scroll'] = st['scroll'] + (card_h + gap)
            elif event.key == pygame.K_HOME:
                st['scroll'] = 0.0
        elif event.type == pygame.MOUSEWHEEL:
            st['scroll'] = max(0.0, st['scroll'] - event.y * 30)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 4:
                st['scroll'] = max(0.0, st['scroll'] - 30)
            elif event.button == 5:
                st['scroll'] = st['scroll'] + 30
            elif event.button == 1:
                for i, m in enumerate(modes):
                    if tab_rect(i).collidepoint(event.pos):
                        if st['mode'] != m:
                            switch_mode(st, m)
                            _play(st, 'ui_select')
                        return None
        return None

    return _run_screen(screen, state, draw, handle)


# ======================================================================
# 统计界面（T4.5）
# ======================================================================
def show_stats_screen(screen, save_system, achievement_system=None, audio=None):
    """统计数据可视化"""
    stats = save_system.get_statistics()
    prog = save_system.get_player_progress()

    def fmt_time(seconds):
        seconds = int(seconds or 0)
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        return f'{h}小时{m}分' if h else (f'{m}分{s}秒' if m else f'{s}秒')

    cards = [
        {'title': f"{stats.get('highest_score', 0):,}", 'subtitle': '单局最高分',
         'border': GOLD, 'right': '🏆', 'title_color': GOLD},
        {'title': f"{stats.get('total_score', 0):,}", 'subtitle': '累计总积分',
         'border': CYAN, 'right': '💎', 'title_color': CYAN},
        {'title': f"{stats.get('max_combo', 0)}", 'subtitle': '历史最高连击',
         'border': ORANGE, 'right': '🔥', 'title_color': ORANGE},
        {'title': f"{stats.get('highest_single_score', 0):,}", 'subtitle': '单次碰撞最高分',
         'border': MAGENTA, 'right': '⚡', 'title_color': MAGENTA},
        {'title': f"{stats.get('total_collisions', 0):,}", 'subtitle': '累计球间碰撞',
         'border': UI_BORDER, 'right': '💥'},
        {'title': f"{stats.get('total_balls_placed', 0):,}", 'subtitle': '累计放置弹球',
         'border': UI_BORDER, 'right': '⚽'},
        {'title': f"{stats.get('total_powerups_collected', 0):,}", 'subtitle': '累计收集道具',
         'border': UI_BORDER, 'right': '🎁'},
        {'title': f"{stats.get('total_bomb_kills', 0):,}", 'subtitle': '炸弹球击杀数',
         'border': UI_BORDER, 'right': '💣'},
        {'title': f"{stats.get('total_balls_lost', 0):,}", 'subtitle': '累计失去弹球',
         'border': UI_BORDER, 'right': '💀'},
        {'title': f"{stats.get('total_obstacle_hits', 0):,}", 'subtitle': '累计撞击障碍',
         'border': UI_BORDER, 'right': '🚧'},
        {'title': fmt_time(prog.get('total_play_time', 0)), 'subtitle': '总游戏时长',
         'border': NEON_GREEN, 'right': '⏱️', 'title_color': NEON_GREEN},
        {'title': f"{prog.get('games_played', 0)} 局 / 通关 {prog.get('games_won', 0)}",
         'subtitle': f'通关率 {save_system.get_clear_rate()}%',
         'border': NEON_GREEN, 'right': '🎮',
         'ratio': (prog.get('games_won', 0) / max(1, prog.get('games_played', 1))),
         'ratio_color': NEON_GREEN},
        {'title': f"最高通关：第 {prog.get('highest_level', 1)} 关",
         'subtitle': f'金币余额 {save_system.get_coins()}',
         'border': GOLD, 'right': '💰', 'title_color': GOLD},
    ]

    if achievement_system is not None:
        rate = achievement_system.get_completion_rate()
        n = sum(1 for a in achievement_system.get_achievement_list().values()
                if a['unlocked'])
        total = len(achievement_system.get_achievement_list())
        cards.append({
            'title': f'成就完成度 {rate:.1f}%',
            'subtitle': f'已解锁 {n} / {total}',
            'border': GOLD, 'right': '🏆', 'ratio': rate / 100.0,
            'ratio_color': GOLD,
        })

    # 球种使用占比（横向条形）
    counts = stats.get('ball_type_counts') or {}
    if counts:
        from models.ball import Ball
        total_balls = sum(counts.values()) or 1
        for bt, n in sorted(counts.items(), key=lambda kv: -kv[1])[:10]:
            name = Ball.BALL_TYPES.get(bt, {}).get('name', bt)
            cards.append({
                'title': f'{name}  ×{n}',
                'subtitle': f'占比 {n / total_balls * 100:.1f}%',
                'border': UI_BORDER, 'right': '',
                'ratio': n / total_balls,
                'ratio_color': CYAN,
            })

    best = max((save_system.get_personal_best(m) for m in LEADERBOARD_MODES), default=0)
    header = f'历史最佳：{best:,} 分'
    return _card_list_screen(screen, '📊 统计数据', NEON_GREEN, cards, audio=audio,
                             header=header, card_h=66,
                             hint_text='ESC 返回 | ↑↓/滚轮 滚动')


# ======================================================================
# 模式选择（T4.1）
# ======================================================================
MODES = [
    ('level', '🏁 闯关模式', GREEN,
     f'目标分 {TARGET_BASE}+(关卡-1)×{TARGET_STEP}，含机关与 Boss，主要玩法'),
    ('endless', '♾️ 无尽模式', CYAN,
     f'扣分无上限，得分 ×{ENDLESS_SCORE_MULTIPLIER}，比谁坚持得久'),
    ('timed', '⏱️ 限时冲刺', ORANGE,
     f'{TIMED_MODE_DURATION_MS // 1000} 秒无扣分，最后 {TIMED_FEVER_LAST_MS // 1000} 秒 FEVER ×{int(TIMED_FEVER_MULTIPLIER)}'),
    ('zen', '🧘 禅模式', MAGENTA,
     '无扣分、无尖刺、无失败，纯粹放松'),
]


def show_mode_select(screen, save_system=None, audio=None):
    """模式选择

    Returns: (mode, level) 或 None（取消）
    """
    highest = save_system.get_highest_level() if save_system else 1
    state = {'audio': audio, 'hover': None, 'level': max(1, highest)}
    ch = 84
    top = 150

    def card_rect(i):
        return pygame.Rect(90, top + i * (ch + 10), WINDOW_WIDTH - 180, ch)

    def draw(surf, st, dt):
        surf.fill((15, 18, 30))
        _title(surf, '选择游戏模式', GOLD, y=40)

        # 关卡选择（仅闯关模式有意义，但统一显示）
        lv_rect = pygame.Rect(WINDOW_WIDTH // 2 - 150, 92, 300, 40)
        _panel(surf, lv_rect, bg=_PANEL_BG_LIGHT, border=UI_BORDER)
        _txt(surf, f'◀   起始关卡：第 {st["level"]} 关   ▶', 18, WHITE,
             lv_rect.center, center=True)

        for i, (mid, name, color, desc) in enumerate(MODES):
            r = card_rect(i)
            hov = (st['hover'] == i)
            _panel(surf, r, bg=_CARD_BG if not hov else (46, 54, 78),
                   border=color, alpha=255, radius=10, width=3 if hov else 2)
            _txt(surf, name, 23, color, (r.x + 20, r.y + 12), bold=True)
            _txt(surf, desc, 14, UI_TEXT_DIM, (r.x + 20, r.y + 46))
            if mid == 'level':
                _txt(surf, f'最高纪录 第{highest}关', 13, GOLD,
                     (r.right - 20, r.y + 14), )
            elif save_system:
                pb = save_system.get_personal_best(mid)
                if pb:
                    _txt(surf, f'最佳 {pb:,}', 13, GOLD, (r.right - 20, r.y + 14))

        _hint(surf, '← → 调整起始关卡 | 点击或按 1-4 选择模式 | ESC 返回')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                _play(st, 'ui_back')
                return MODE_SELECT_CANCEL
            if event.key in (pygame.K_LEFT, pygame.K_DOWN, pygame.K_a):
                st['level'] = max(1, st['level'] - 1)
                _play(st, 'ui_move')
            elif event.key in (pygame.K_RIGHT, pygame.K_UP, pygame.K_d):
                st['level'] = min(99, st['level'] + 1)
                _play(st, 'ui_move')
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                idx = event.key - pygame.K_1
                if idx < len(MODES):
                    _play(st, 'ui_select')
                    return (MODES[idx][0], st['level'])
            elif event.key == pygame.K_RETURN:
                _play(st, 'ui_select')
                return ('level', st['level'])
        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            for i in range(len(MODES)):
                if card_rect(i).collidepoint(event.pos):
                    st['hover'] = i
            # 关卡调整区悬停
            if pygame.Rect(WINDOW_WIDTH // 2 - 150, 92, 300, 40).collidepoint(event.pos):
                st['hover'] = 'level'
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            lv = pygame.Rect(WINDOW_WIDTH // 2 - 150, 92, 300, 40)
            if lv.collidepoint(event.pos):
                mx = event.pos[0]
                if mx < WINDOW_WIDTH // 2:
                    st['level'] = max(1, st['level'] - 1)
                else:
                    st['level'] = min(99, st['level'] + 1)
                _play(st, 'ui_move')
                return None
            for i, (mid, _, _, _) in enumerate(MODES):
                if card_rect(i).collidepoint(event.pos):
                    _play(st, 'ui_select')
                    return (mid, st['level'])
        return None

    result = _run_screen(screen, state, draw, handle, quit_exits=False)
    # 内部取消哨兵 → 对外统一为 None（调用方只需判断是否为 tuple）
    # 'quit'（用户关闭窗口）原样透传，便于调用方退出程序
    if result == MODE_SELECT_CANCEL:
        return None
    return result


# ======================================================================
# 兼容旧接口（launcher 早期版本可能引用）
# ======================================================================
def show_message_screen(screen, title, message, sub_message=None, audio=None):
    """简版消息界面（保留兼容）

    Returns: 'restart' | 'next_level' | 'menu'
    """
    state = {'audio': audio, 'hover': None}
    buttons = [('restart', '重新开始 (R)', GREEN)]
    if sub_message:
        buttons.append(('next_level', '下一关 (N)', BLUE))
    buttons.append(('menu', '返回主菜单 (ESC)', ORANGE))

    bw, bh = 230, 48
    y0 = WINDOW_HEIGHT // 2 + 40

    def btn_rect(i):
        return pygame.Rect(WINDOW_WIDTH // 2 - bw // 2, y0 + i * (bh + 12), bw, bh)

    def draw(surf, st, dt):
        surf.fill((16, 19, 30))
        _txt(surf, title, 54, GOLD, (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 90),
             center=True, bold=True)
        _txt(surf, message, 22, WHITE, (WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 - 30),
             center=True)
        for i, (_, label, color) in enumerate(buttons):
            _button(surf, btn_rect(i), label, color, hovered=(st['hover'] == i), size=19)
        _hint(surf, '点击按钮或按对应快捷键')

    def handle(event, st, dt):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                return 'restart'
            if event.key == pygame.K_n and sub_message:
                return 'next_level'
            if event.key == pygame.K_ESCAPE:
                return 'menu'
        elif event.type == pygame.MOUSEMOTION:
            st['hover'] = None
            for i in range(len(buttons)):
                if btn_rect(i).collidepoint(event.pos):
                    st['hover'] = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (key, _, _) in enumerate(buttons):
                if btn_rect(i).collidepoint(event.pos):
                    return key
        return None

    return _run_screen(screen, state, draw, handle, quit_exits=False)
