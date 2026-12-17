"""端到端集成测试：真实运行游戏主循环（v5.0 迭代验收用，非游戏代码）

这是唯一能验证「游戏真的能玩」的测试。此前的单元测试只覆盖了各模块，
但 main.py 的主循环、事件分发、渲染管线、结算流程从未被真正执行过。

验证目标（对应方案文档 §6 回归测试清单）：
- 6.1 基础冒烟：能启动、能放球、能碰撞得分、能渲染、能退出
- 6.2 系统生效：9 种道具、5 项商店升级、成就奖励发放
- 6.3 数值正确性：B01 线性增长（非指数）、飘字与结算一致、扣分上限
- 6.4 物理边界：不卡死、不 IndexError、球数不失控
- 6.5 性能：20 球 + 高密度特效下帧率
- 崩溃排查：任何未捕获异常都会被记录并报告

做法：注入受控的事件流与时间，让 main() 在无人值守下自主游玩若干秒，
然后强制投递 ESC/QUIT 让其正常结算返回。
"""
import os
import sys
import time
import math
import random
import tempfile
import threading
import traceback

HARD_TIMEOUT = 300
LOG = []


def log(msg):
    LOG.append(msg)
    print(msg)
    sys.stdout.flush()


def _watchdog():
    time.sleep(HARD_TIMEOUT)
    print(f'\n[WATCHDOG] 超过 {HARD_TIMEOUT}s 未结束，强制退出（疑似主循环死循环）')
    print(f'[WATCHDOG] 已完成 {len(CHECKS)} 项断言')
    for n, ok in CHECKS:
        if not ok:
            print('  FAIL -', n)
    os._exit(2)


threading.Thread(target=_watchdog, daemon=True).start()

PROJ = r'D:\Workspace\Non-sandboxed\ball-game'
sys.path.insert(0, PROJ)
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['SDL_VIDEODRIVER'] = 'dummy'

import pygame
pygame.init()

import constants as C
import save_system as save_mod

# 关键：把存档重定向到临时文件，绝不污染玩家真实存档
TMP_SAVE = os.path.join(tempfile.gettempdir(), 'v5_e2e_save.json')
for f in (TMP_SAVE,):
    if os.path.exists(f):
        os.remove(f)
save_mod.get_save_path = lambda: TMP_SAVE
save_mod.get_base_dir = lambda: tempfile.gettempdir()


def _hash_real_save():
    """计算玩家真实存档的内容哈希（用于验证测试未污染它）"""
    import hashlib
    p = os.path.join(PROJ, 'save_data.json')
    if not os.path.exists(p):
        return 'ABSENT'
    try:
        with open(p, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()[:16]
    except Exception as e:
        return f'ERR:{e}'


REAL_SAVE_HASH_BEFORE = _hash_real_save()

import main as game
from game_context import GameContext
from models.ball import Ball

CHECKS = []


def check(name, cond, extra=''):
    CHECKS.append((name, bool(cond)))
    print(f'  [{"PASS" if cond else "FAIL"}] {name}' + (f'  {extra}' if extra else ''))
    sys.stdout.flush()


# ----------------------------------------------------------------------
# 事件注入：模拟真实玩家操作
# ----------------------------------------------------------------------
class ScriptedDriver:
    """按脚本驱动 main() 的事件流

    每 tick 生成一批事件：定期放球、偶尔按键，最后投递退出事件。
    """

    def __init__(self, total_frames=600, click_every=25, exit_event=None,
                 seed=1234, exit_key_tries=4):
        self.total_frames = total_frames
        self.click_every = click_every
        self.exit_event = exit_event or pygame.event.Event(pygame.QUIT)
        self.exit_key_tries = exit_key_tries
        self.frame = 0
        self.rng = random.Random(seed)
        self._real_get = None
        self._real_ticks = None
        self._real_clock = None
        self.base_ticks = 0
        self.clicks = 0
        self.errors = []
        # 虚拟时钟：每帧固定推进一个帧步长，使「N 帧」恒等于 N/FPS 秒游戏时间。
        # 背景：游戏用 pygame.time.get_ticks() 算 dt（main.py 主循环），
        # 若只替换事件源而保留真实时钟，同样帧数覆盖的游戏内时间会随机器
        # 渲染速度漂移 —— 曾导致「碰撞数已统计」偶发假失败（快机器上球还没
        # 来得及相撞就用完帧预算）。虚拟化后结果完全确定、可复现。
        self.vnow = 0.0
        self.step_ms = 1000.0 / C.FPS
        self.frames_ticked = 0
        # QUIT 兜底事件：确保任何情况下都能干净退出（避免 ESC 暂停↔继续死循环）
        self._quit_event = pygame.event.Event(pygame.QUIT)

    def __enter__(self):
        self._real_get = pygame.event.get
        self._real_ticks = pygame.time.get_ticks
        self._real_clock = pygame.time.Clock
        outer = self
        self.base_ticks = self._real_ticks()

        def fake_ticks():
            return int(outer.vnow)

        class VirtualClock:
            """替代 pygame.time.Clock：不真实等待，按固定步长计时

            注意用「替换模块属性」而非给 Clock 类打补丁 ——
            pygame.time.Clock 是 C 扩展类型，无法设置类属性。
            """

            def tick(self, fps=0):
                outer.frames_ticked += 1
                return int(outer.step_ms)

            def tick_busy_loop(self, fps=0):
                return self.tick(fps)

            def get_time(self):
                return int(outer.step_ms)

            def get_rawtime(self):
                return int(outer.step_ms)

            def get_fps(self):
                return float(C.FPS)

        def fake_get(*a, **k):
            outer.frame += 1
            outer.vnow += outer.step_ms      # 每帧推进固定游戏时间
            evs = []

            over = outer.frame - outer.total_frames
            if over > 0:
                # 帧预算用尽：先注入指定退出键若干次，之后强制 QUIT 兜底。
                # 原因：ESC 会开暂停菜单、暂停里 ESC 又立即继续 → 无限循环；
                # N 键在未通关时无效果 → 永远注入。QUIT 保证干净退出。
                if over <= outer.exit_key_tries:
                    return [outer.exit_event]
                return [outer._quit_event]

            # 定期放球（模拟玩家点击）
            if outer.frame % outer.click_every == 1:
                x = outer.rng.randint(60, C.WINDOW_WIDTH - 60)
                y = outer.rng.randint(60, C.WINDOW_HEIGHT - 60)
                evs.append(pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y)))
                outer.clicks += 1

            return evs

        pygame.event.get = fake_get
        pygame.time.get_ticks = fake_ticks
        pygame.time.Clock = VirtualClock
        return self

    def __exit__(self, *exc):
        pygame.event.get = self._real_get
        pygame.time.get_ticks = self._real_ticks
        pygame.time.Clock = self._real_clock
        if exc and exc[0]:
            self.errors.append(''.join(traceback.format_exception(*exc)))
        return False


# ----------------------------------------------------------------------
# 捕获 main() 内部异常
# ----------------------------------------------------------------------
def run_main(level, mode, frames, click_every=25, exit_key=pygame.K_ESCAPE,
             seed=1234):
    """运行 main() 并返回 (result, error)"""
    err = None
    result = None
    # 同时播种游戏内部使用的全局 random（球种/道具掉落），使物理可复现
    random.seed(seed)
    exit_event = pygame.event.Event(pygame.KEYDOWN, key=exit_key)
    try:
        with ScriptedDriver(total_frames=frames, click_every=click_every,
                            exit_event=exit_event, seed=seed):
            result = game.main(level, mode)
    except SystemExit:
        err = 'SystemExit（不应从 main 抛出）'
    except Exception:
        err = traceback.format_exc()
    return result, err


print('=== 6.1 基础冒烟：闯关模式第 1 关 ===')
t0 = time.perf_counter()
res, err = run_main(1, 'level', frames=900, click_every=20, seed=1)
el = time.perf_counter() - t0
check('闯关模式可运行且不崩溃', err is None, err or '')
if err:
    print(err[:3000])
check('main() 返回 3 元组（修复 B02）',
      isinstance(res, tuple) and len(res) == 3, f'返回={res!r}')
if isinstance(res, tuple) and len(res) == 3:
    score, won, action = res
    check('返回的 score 为数值', isinstance(score, (int, float)), f'score={score}')
    check('返回的 won 为布尔', isinstance(won, bool), f'won={won}')
    check('返回的 action 合法',
          action in (game.ACTION_QUIT, game.ACTION_RESTART,
                     game.ACTION_NEXT, game.ACTION_MENU), f'action={action}')
    # 不变式（恒成立，不受结算界面随机点击影响）：
    #   结算界面只在通关(won=True)时才提供「下一关」按钮，
    #   因此 action==NEXT 必然蕴含 won==True。
    # 反向不成立：won=True 时若 ESC 退出会返回 MENU，随机点击也可能误触
    # 「重新开始」返回 RESTART，故不对 won=True 的 action 做强约束。
    if action == game.ACTION_NEXT:
        check('不变式：NEXT 必然蕴含 won=True', won is True, f'action={action} won={won}')
    if won:
        check('通关分数达到目标分', score >= C.TARGET_BASE,
              f'score={score} 目标={C.TARGET_BASE}')
    # 注意：score 可能为负（扣分可扣穿，属合法），故不断言 score>0；
    # 玩法是否运转由后面的存档增量（碰撞数/放球数）客观证明。
    print(f'    本局结果 score={score} won={won} action={action}')
print(f'  900 帧耗时 {el:.2f}s（≈{900 / max(el, 0.01):.0f} FPS）')

print()
print('=== 存档与金币结算 ===')
S = save_mod.SaveSystem(save_path=TMP_SAVE)
prog = S.get_player_progress()
stats = S.get_statistics()
print(f'  games_played={prog["games_played"]} highest_level={prog["highest_level"]}')
print(f'  collisions={stats["total_collisions"]} balls_placed={stats["total_balls_placed"]}')
print(f'  powerups={stats["total_powerups_collected"]} coins={S.get_coins()}')
check('对局已记入存档', prog['games_played'] >= 1, f'games_played={prog["games_played"]}')
check('碰撞数已统计', stats['total_collisions'] > 0,
      f'collisions={stats["total_collisions"]}')
check('放球数已统计', stats['total_balls_placed'] > 0,
      f'placed={stats["total_balls_placed"]}')
check('存档写入的是临时路径而非真实存档',
      os.path.exists(TMP_SAVE), f'exists={os.path.exists(TMP_SAVE)}')
REAL_SAVE_HASH_AFTER = _hash_real_save()
check('真实存档内容与测试前完全一致（未被污染）',
      REAL_SAVE_HASH_AFTER == REAL_SAVE_HASH_BEFORE,
      f'before={REAL_SAVE_HASH_BEFORE} after={REAL_SAVE_HASH_AFTER}')

print()
print('=== 6.2 道具系统：逐一验证 9 种道具真实生效（B03）===')
from models.powerup import PowerUp
from main import apply_powerup, settle_score

for ptype, info in PowerUp.POWERUP_TYPES.items():
    ctx = GameContext(level=6, mode='level')
    ctx.audio = None
    # 放 6 个球以便观察效果
    for i in range(6):
        b = Ball(120 + i * 60, 200 + (i % 3) * 80, level=6)
        ctx.balls.append(b)
    ctx.score = 20000
    before = {
        'score': ctx.score,
        'balls': len(ctx.balls),
        'speeds': [round(b.current_speed(), 2) for b in ctx.balls],
        'active': dict(ctx.active_powerups),
        'rainbow': ctx.rainbow_charges,
        'precision': ctx.precision_charges,
        'slow': [b.slow_factor for b in ctx.balls],
    }

    pu = PowerUp(200, 200, powerup_type=ptype)
    try:
        name = apply_powerup(ctx, pu)
        apply_err = None
    except Exception:
        name = None
        apply_err = traceback.format_exc()

    after = {
        'score': ctx.score,
        'balls': len(ctx.balls),
        'speeds': [round(b.current_speed(), 2) for b in ctx.balls],
        'active': dict(ctx.active_powerups),
        'rainbow': ctx.rainbow_charges,
        'precision': ctx.precision_charges,
    }

    check(f'道具 {info["name"]}({ptype}) 施加无异常', apply_err is None,
          apply_err.splitlines()[-1] if apply_err else '')

    # 每种道具必须产生可观察的状态变化
    changed = False
    detail = ''
    if ptype in ('freeze', 'double_score', 'shield', 'speed_boost', 'magnet'):
        changed = ptype in after['active']
        detail = f'active={list(after["active"])}'
    elif ptype == 'super_bomb':
        changed = after['balls'] < before['balls'] or after['score'] > before['score']
        detail = f"球 {before['balls']}→{after['balls']} 分 {before['score']}→{after['score']}"
    elif ptype == 'rainbow_rain':
        changed = after['rainbow'] == C.RAINBOW_RAIN_CHARGES
        detail = f'rainbow_charges={after["rainbow"]}'
    elif ptype == 'precision_strike':
        changed = after['precision'] >= C.PRECISION_STRIKE_CHARGES
        detail = f'precision_charges={after["precision"]}'
    elif ptype == 'time_rewind':
        # 无快照时不恢复球，但不应崩溃；先制造快照再验证
        ctx2 = GameContext(level=6)
        ctx2.audio = None
        vb = Ball(200, 200, level=6)
        ctx2.balls.append(vb)
        ctx2.snapshot_ball(vb)
        ctx2.balls.clear()
        pu2 = PowerUp(200, 200, powerup_type='time_rewind')
        apply_powerup(ctx2, pu2)
        changed = len(ctx2.balls) == 1
        detail = f'恢复球数={len(ctx2.balls)}'

    check(f'道具 {info["name"]} 产生可观察效果', changed, detail)

print()
print('=== 精准打击 ×5 实际结算（B03 传说道具）===')
ctx = GameContext(level=6)
ctx.audio = None
ctx.score = 1000
ctx.precision_charges = 1
b1 = Ball(300, 300, ball_type='normal', level=6)
b2 = Ball(340, 300, ball_type='normal', level=6)
ctx.balls.extend([b1, b2])
base = b1.get_collision_score() + b2.get_collision_score()
gained, used = settle_score(ctx, base, use_combo=False)
check('精准打击生效（×5）', gained == int(round(base * C.PRECISION_STRIKE_MULTIPLIER)),
      f'base={base} gained={gained} 期望={int(round(base * 5))}')
check('精准打击消耗一次', ctx.precision_charges == 0)
check('分数按 gained 增加', ctx.score == 1000 + gained, f'score={ctx.score}')

print()
print('=== 积分加倍：撞墙与碰撞共用 10 次额度（B13）===')
ctx = GameContext(level=1)
ctx.audio = None
ctx.activate_powerup('double_score', 30000)
uses = 0
for i in range(12):
    settle_score(ctx, 100, use_combo=False, consume_double=True)
    if ctx.is_active('double_score'):
        uses = ctx.double_score_uses
check('积分加倍在 10 次后失效', not ctx.is_active('double_score'),
      f'剩余次数={ctx.double_score_uses}')

print()
print('=== 6.3 B01 核心：连击下总分线性增长（非指数）===')
ctx = GameContext(level=1)
ctx.audio = None
ctx.score = 1000
history = []
for i in range(60):
    combo, mult, tier = ctx.register_collision()
    g, _ = settle_score(ctx, 50, use_combo=True)
    history.append((combo, mult, g, ctx.score))

gains = [h[2] for h in history]
final = ctx.score
expected = 1000 + sum(gains)
check('60 连击后总分等于逐次加分之和（线性）', final == expected,
      f'score={final} 期望={expected}')
check('单次加分有上界（≤ base×3）', max(gains) <= 50 * 3.0, f'最大单次={max(gains)}')
check('总分未出现指数级暴涨', final < 1000 + 50 * 3.0 * 60,
      f'final={final} 上界={1000 + 50 * 3 * 60}')
print(f'  连击倍率轨迹: {[h[1] for h in history[::10]]}')
print(f'  最终分数: {final}（60 次碰撞，base=50）')

print()
print('=== 扣分上限与计时器（B12 + T1.2）===')
ctx = GameContext(level=1)
ctx.audio = None
# 推进 1 小时（模拟极长局）
ctx.elapsed_ms = 3600 * 1000
pen = ctx.current_penalty()
check('扣分不超过上限 200', pen <= C.PENALTY_CAP, f'实际={pen}')
check('扣分正好达到上限', pen == C.PENALTY_CAP, f'实际={pen}')

ctx2 = GameContext(level=1)
ctx2.audio = None
# 无球时推进 10 秒，不应累积爆发扣分
ticks = 0
for _ in range(10):
    ticks += ctx2.advance_time(1000)
check('无球时计时器推进 10 次', ticks == 10, f'ticks={ticks}')
check('无球时不扣分', ctx2.should_apply_penalty() is False)
ctx2.balls.append(Ball(100, 100))
ctx2.score = 5000
before = ctx2.score
n = ctx2.advance_time(1000)
if ctx2.should_apply_penalty():
    ctx2.sub_score(ctx2.current_penalty())
check('有球时单次只扣一次分', before - ctx2.score == ctx2.current_penalty(),
      f'扣了 {before - ctx2.score}，应为 {ctx2.current_penalty()}')

print()
print('=== 6.4 长时间高压运行：稳定性与性能 ===')
# 高关卡（有 Boss + 全部机关 + 全部球种）
# 注意：最终分数为负是**合法**的 —— 扣分可在「积分<100 删球」时扣穿到负值，
# 随后球被清空判负结束。因此不能用 score>0 作为健康指标。
# 改用**存档增量**（碰撞数、放球数、对局数）作为玩法运转的客观证据。
stability_collisions = 0
stability_placed = 0
for lv, md, frames, label, seed in [
    (5, 'level', 300, '第5关(Boss+机关)', 5001),
    (10, 'level', 300, '第10关(Boss+全机关)', 10001),
    (1, 'endless', 240, '无尽模式', 2001),
    (1, 'timed', 240, '限时冲刺', 3001),
    (1, 'zen', 180, '禅模式', 4001),
]:
    st_before = save_mod.SaveSystem(save_path=TMP_SAVE).get_statistics()
    prog_before = save_mod.SaveSystem(save_path=TMP_SAVE).get_player_progress()

    t0 = time.perf_counter()
    res, err = run_main(lv, md, frames=frames, click_every=12, seed=seed)
    el = time.perf_counter() - t0
    fps = frames / max(el, 0.001)
    check(f'{label} 不崩溃', err is None, (err or '').splitlines()[-1] if err else '')
    if err:
        print(err[:2500])
    check(f'{label} 返回 3 元组', isinstance(res, tuple) and len(res) == 3,
          f'返回={res!r}')

    st_after = save_mod.SaveSystem(save_path=TMP_SAVE).get_statistics()
    prog_after = save_mod.SaveSystem(save_path=TMP_SAVE).get_player_progress()
    d_collisions = st_after['total_collisions'] - st_before['total_collisions']
    d_placed = st_after['total_balls_placed'] - st_before['total_balls_placed']
    d_games = prog_after['games_played'] - prog_before['games_played']

    check(f'{label} 玩法运转（放球数增加）', d_placed > 0, f'放球 +{d_placed}')
    # 碰撞数按**聚合**校验（见循环后）：单模式短跑受球价/初始分/种子影响，
    # 可能放球少且未在窗口内相撞（如限时冲刺球价固定 100、初始 400 分最多 7 球），
    # 因此不在单模式上强制「必有碰撞」，避免脆弱假失败。
    stability_collisions += d_collisions
    stability_placed += d_placed
    check(f'{label} 对局已记入存档', d_games >= 1, f'对局 +{d_games}')
    if isinstance(res, tuple) and len(res) == 3:
        print(f'    score={res[0]} won={res[1]} action={res[2]} '
              f'碰撞+{d_collisions} 放球+{d_placed}')
    print(f'    {frames} 帧 / {el:.2f}s ≈ {fps:.0f} FPS')

# 聚合校验：所有稳定性跑合计必须产生碰撞（闯关模式单局即产生数百次），
# 以此端到端证明碰撞管线工作，而不依赖任何单模式短跑的运气。
check('稳定性测试聚合：碰撞管线端到端工作', stability_collisions > 0,
      f'合计碰撞 +{stability_collisions}，合计放球 +{stability_placed}')

print()
print('=== 6.4 密集放球压力测试（球数上限与分裂球）===')
res, err = run_main(6, 'level', frames=1200, click_every=3, seed=777)
check('高频放球不崩溃', err is None, (err or '').splitlines()[-1] if err else '')
if err:
    print(err[:2500])

print()
print('=== R 键重开与 N 键下一关（B02 回归点）===')
res, err = run_main(1, 'level', frames=60, click_every=20, exit_key=pygame.K_r, seed=5)
check('按 R 不崩溃', err is None, (err or '').splitlines()[-1] if err else '')
check('按 R 返回 RESTART（而非 None）',
      isinstance(res, tuple) and res[2] == game.ACTION_RESTART, f'返回={res!r}')

# N 键在未通关时不应触发下一关
res, err = run_main(1, 'level', frames=60, click_every=20, exit_key=pygame.K_n, seed=6)
check('按 N 不崩溃', err is None, (err or '').splitlines()[-1] if err else '')
check('未通关按 N 不进入下一关',
      isinstance(res, tuple) and res[2] != game.ACTION_NEXT, f'返回={res!r}')

print()
print('=== 字体缓存与内存（P01-P03）===')
from ui.font_manager import FontManager
f_before = FontManager.stats()
run_main(1, 'level', frames=400, click_every=20, seed=42)
f_after = FontManager.stats()
print(f'  字体缓存: {f_before} → {f_after}')
check('400 帧后字体缓存增量极小', f_after - f_before <= 20,
      f'增量={f_after - f_before}')

from models.particle import Particle
check('粒子 Surface 缓存有上限',
      len(Particle._surface_cache) <= Particle._CACHE_LIMIT + 60,
      f'缓存={len(Particle._surface_cache)} 上限={Particle._CACHE_LIMIT}')

print()
print('=== 商店升级端到端（B05）===')
S2 = save_mod.SaveSystem(save_path=TMP_SAVE)
S2.set_coins(99999)
S2.flush()
shop = __import__('systems.shop_system', fromlist=['ShopSystem']).ShopSystem(S2)
for iid in list(shop.shop_items.keys()):
    ok, msg = shop.purchase_item(iid)
    if not ok:
        print(f'    购买 {iid} 失败: {msg}')
ups = shop.get_active_upgrades()
check('5 项升级全部购买成功', len(ups) == 5, f'实际={len(ups)}: {sorted(ups)}')
check('购买记录已落盘（修复 B28）',
      len(save_mod.SaveSystem(save_path=TMP_SAVE).get_shop_purchases()) == 5,
      str(save_mod.SaveSystem(save_path=TMP_SAVE).get_shop_purchases()))

# 用买齐升级的配置跑一局，验证升级真的改变了游戏
ctx_up = GameContext(level=1, mode='level', upgrades=ups)
check('升级后初始积分提高', ctx_up.score == C.INITIAL_SCORE + 200,
      f'score={ctx_up.score}')
check('升级后免费球增加', ctx_up.free_balls == C.FREE_BALLS + 1,
      f'free={ctx_up.free_balls}')
check('升级后球价打折', ctx_up.ball_price() == int(C.BALL_PRICE_BASE * 0.8),
      f'price={ctx_up.ball_price()}')
base_pen = GameContext(level=1).current_penalty()
check('升级后扣分减免', ctx_up.current_penalty() == int(base_pen * 0.9),
      f'{base_pen} → {ctx_up.current_penalty()}')

res, err = run_main(1, 'level', frames=400, click_every=25, seed=99)
check('买齐升级后可正常游玩', err is None, (err or '').splitlines()[-1] if err else '')

print()
print('=== 成就奖励真实发放（B06 + T1.5）===')
S3 = save_mod.SaveSystem(save_path=TMP_SAVE)
from systems.achievement_system import AchievementSystem
ach = AchievementSystem(S3)
ach.reset_session()
ctx3 = GameContext(level=1)
ctx3.audio = None
ctx3.banner_queue = __import__('models', fromlist=['AchievementBannerQueue']).AchievementBannerQueue()
ctx3.score = 40000
# 模拟高连击与大量道具
for i in range(15):
    ctx3.register_collision()
    ctx3.stats.frame_powerups += 2
ctx3.balls.extend([Ball(100 + i * 10, 100) for i in range(20)])
from main import process_achievements
unlocked_total = 0
for _ in range(6):
    newly = process_achievements(ctx3, ach, False, 0)
    unlocked_total += len(newly)
check('成就可解锁', unlocked_total > 0, f'本局解锁={unlocked_total}')
score_after = ctx3.score
check('成就奖励已加入当局分数', score_after > 40000,
      f'分数 40000 → {score_after}（含成就奖励）')
unlocked_ids = [k for k, v in ach.achievements.items() if v['unlocked']]
print(f'  已解锁成就: {unlocked_ids}')
check('道具类成就 A10 可解锁', 'A10' in unlocked_ids,
      f'收集道具数={ach.total_powerups}')
check('A15 未白送（未通关不应解锁）', 'A15' not in unlocked_ids)

print()
print('=== launcher 可导入（B07 递归改循环）===')
try:
    import launcher
    imp_err = None
except Exception:
    imp_err = traceback.format_exc()
check('launcher 可导入', imp_err is None,
      imp_err.splitlines()[-1] if imp_err else '')
if imp_err:
    print(imp_err[:2000])
if imp_err is None:
    check('launcher 暴露 run_game_loop（循环驱动）',
          hasattr(launcher, 'run_game_loop'))
    check('launcher 菜单项定义齐全', len(launcher.MENU_ITEMS) >= 9,
          f'实际={len(launcher.MENU_ITEMS)}')

    # 检测「用 __init__ 当重置」的反模式：必须分析**实际代码**而非文本，
    # 因为 launcher.py 的文档注释里就写着这个字符串（描述它已被移除）。
    # 用 AST 找出形如 obj.__init__(...) 的**调用**节点。
    import ast as _ast
    _src = open(os.path.join(PROJ, 'launcher.py'), encoding='utf-8').read()
    _tree = _ast.parse(_src)
    _bad_calls = []
    for _node in _ast.walk(_tree):
        if (isinstance(_node, _ast.Call)
                and isinstance(_node.func, _ast.Attribute)
                and _node.func.attr == '__init__'):
            _bad_calls.append(_node.lineno)
    check('launcher 代码中无 __init__ 式重置反模式（AST 校验）',
          not _bad_calls, f'违规行号={_bad_calls}')

# 清理
if os.path.exists(TMP_SAVE):
    os.remove(TMP_SAVE)

print()
total = len(CHECKS)
passed = sum(1 for _, ok in CHECKS if ok)
print(f'=== 端到端集成测试汇总: {passed}/{total} PASS ===')
if passed != total:
    print('失败项:')
    for name, ok in CHECKS:
        if not ok:
            print('  -', name)
    sys.exit(1)
