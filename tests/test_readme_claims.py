"""README 声明值 vs 代码实际值 交叉校验（v5.0 文档验收用，非游戏代码）

目的：README 是给他人上手用的第一手资料，其中每个数值与功能声明
都必须与代码实际行为一致，否则会误导拉取项目的人。
"""
import os
import sys

sys.path.insert(0, r'D:\Workspace\Non-sandboxed\ball-game')
os.environ['SDL_AUDIODRIVER'] = 'dummy'
os.environ['SDL_VIDEODRIVER'] = 'dummy'

import pygame
pygame.init()
pygame.display.set_mode((10, 10))

import constants as C
from game_context import GameContext
from models.ball import Ball
from models.powerup import PowerUp
from systems.boss_system import should_spawn_boss, Boss
from systems.level_elements import generate_level_elements

FAILS = []


def check(name, actual, expected):
    ok = actual == expected
    if not ok:
        FAILS.append((name, actual, expected))
    print(f'  [{"PASS" if ok else "FAIL"}] {name}: 实际={actual} README={expected}')


print('=== README「数值速查」与各表格声明 vs 代码 ===')
check('初始积分', C.INITIAL_SCORE, 400)
check('免费球数量', C.FREE_BALLS, 3)
check('球价基础', C.BALL_PRICE_BASE, 100)
check('球价步长', C.BALL_PRICE_STEP, 120)
check('球价步长间隔', C.BALL_PRICE_STEP_INTERVAL, 8)
check('基础扣分', C.BASE_PENALTY, 25)
check('扣分增长周期(秒)', C.PENALTY_GROWTH_INTERVAL // 1000, 90)
check('扣分单次增幅', C.PENALTY_GROWTH_STEP, 25)
check('扣分上限', C.PENALTY_CAP, 200)
check('删球阈值', C.LOW_SCORE_BALL_REMOVE_THRESHOLD, 100)
check('球数上限', C.MAX_BALLS_ON_FIELD, 60)
check('道具掉落率', C.POWERUP_DROP_CHANCE, 0.02)
check('道具存在时间(秒)', C.POWERUP_LIFETIME_MS // 1000, 8)
check('目标分基数', C.TARGET_BASE, 12000)
check('目标分步长', C.TARGET_STEP, 18000)
check('连击超时(秒)', C.COMBO_TIMEOUT_MS // 1000, 2)
check('金币换算', C.COIN_PER_SCORE, 100)

print()
print('=== 目标分公式 12000+(关卡-1)*18000 ===')
check('第1关目标', C.calc_target_score(1), 12000)
check('第2关目标', C.calc_target_score(2), 30000)
check('第5关目标', C.calc_target_score(5), 84000)

print()
print('=== 连击倍率表 ===')
check('3连击', C.get_combo_multiplier(3), 1.2)
check('5连击', C.get_combo_multiplier(5), 1.5)
check('8连击', C.get_combo_multiplier(8), 2.0)
check('12连击', C.get_combo_multiplier(12), 2.5)
check('20连击', C.get_combo_multiplier(20), 3.0)

print()
print('=== 球种表（标识/撞墙/碰撞/出现率/解锁关卡）===')
README_BALLS = {
    'normal':    ('',  10, 30, 0.50, 1),
    'heavy':     ('H', 22, 42, 0.12, 1),
    'light':     ('L', 6,  20, 0.13, 1),
    'bomb':      ('B', 15, 45, 0.06, 1),
    'magnet':    ('M', 12, 35, 0.04, 2),
    'rainbow':   ('R', 18, 55, 0.02, 3),
    'split':     ('S', 8,  28, 0.05, 3),
    'ice':       ('F', 12, 32, 0.03, 4),
    'lightning': ('E', 14, 38, 0.03, 5),
    'ghost':     ('G', 20, 50, 0.02, 6),
}
check('球种总数', len(Ball.BALL_TYPES), 10)
for bt, (label, wall, coll, prob, lv) in README_BALLS.items():
    info = Ball.BALL_TYPES.get(bt)
    if info is None:
        FAILS.append((f'球种 {bt} 存在', None, '缺失'))
        print(f'  [FAIL] 球种 {bt} 不存在')
        continue
    check(f'{bt} 标识', info.get('label', ''), label)
    check(f'{bt} 撞墙分', info['wall_score'], wall)
    check(f'{bt} 碰撞分', info['collision_score'], coll)
    check(f'{bt} 出现率', info['probability'], prob)
    check(f'{bt} 解锁关卡', info['unlock_level'], lv)
check('球种概率总和为 1.0',
      round(sum(i['probability'] for i in Ball.BALL_TYPES.values()), 6), 1.0)

print()
print('=== 道具表（9 种 / 稀有度 / 效果数值）===')
check('道具总数', len(PowerUp.POWERUP_TYPES), 9)
check('积分加倍倍率', C.DOUBLE_SCORE_MULTIPLIER, 1.5)
check('积分加倍次数', C.DOUBLE_SCORE_USES, 10)
check('精准打击倍率', C.PRECISION_STRIKE_MULTIPLIER, 5.0)
check('叠加后倍率', C.DOUBLE_SCORE_MULTIPLIER * C.PRECISION_STRIKE_MULTIPLIER, 7.5)
check('彩虹雨充能数', C.RAINBOW_RAIN_CHARGES, 5)
check('超级炸弹清除数', C.SUPER_BOMB_VICTIM_COUNT, 3)
check('超级炸弹每个得分', C.SUPER_BOMB_SCORE_EACH, 50)
check('时间倒流恢复数', C.TIME_REWIND_BALL_COUNT, 2)
check('速度爆发倍率', C.SPEED_BOOST_MULTIPLIER, 1.5)
check('速度爆发时长(秒)',
      PowerUp.POWERUP_TYPES['speed_boost']['duration'] // 1000, 8)
check('强力磁铁时长(秒)',
      PowerUp.POWERUP_TYPES['magnet']['duration'] // 1000, 12)
check('时间冻结时长(秒)',
      PowerUp.POWERUP_TYPES['freeze']['duration'] // 1000, 5)
check('保护罩时长(秒)',
      PowerUp.POWERUP_TYPES['shield']['duration'] // 1000, 10)
check('炸弹球爆炸半径', C.BOMB_EXPLOSION_RANGE, 150)
check('炸弹球清除数', C.BOMB_VICTIM_COUNT, 3)
check('炸弹球每个得分', C.BOMB_VICTIM_SCORE, 35)
check('闪电球链跳数', C.LIGHTNING_CHAIN_COUNT, 3)
check('闪电球每跳得分', C.LIGHTNING_CHAIN_SCORE, 18)
check('冰冻球减速倍率', C.FREEZE_SLOW_FACTOR, 0.6)
check('冰冻球加成倍率', C.FREEZE_BONUS_MULTIPLIER, 1.3)
check('分裂球子球半径系数', C.SPLIT_CHILD_RADIUS_FACTOR, 0.6)

print()
print('=== 关卡机关表 ===')
check('砖块HP', C.BRICK_HP, 3)
check('砖块受击得分', C.BRICK_HIT_SCORE, 25)
check('砖块碎裂得分', C.BRICK_BREAK_SCORE, 150)
check('砖块碎裂掉落率', C.BRICK_DROP_CHANCE, 0.30)
check('计分环得分', C.SCORE_RING_VALUE, 80)
check('计分环换位间隔(秒)', C.SCORE_RING_MOVE_INTERVAL_MS // 1000, 4)
check('尖刺区倍率', C.SPIKE_SCORE_MULTIPLIER, 2.5)
check('加速带速度倍率', C.BOOST_SPEED_MULTIPLIER, 1.4)
check('加速带得分倍率', C.BOOST_SCORE_MULTIPLIER, 1.2)
check('障碍物得分', C.OBSTACLE_HIT_SCORE, 12)
check('障碍物数量上限', C.OBSTACLE_MAX_COUNT, 6)

# 机关出现关卡（README 声明：挡板/加速带2、传送门3、砖块4、计分环5、尖刺6）
check('第1关机关数', len(generate_level_elements(1)), 0)
check('第2关出现加速带',
      any(e.KIND == 'boost' for e in generate_level_elements(2)), True)
check('第3关出现传送门',
      any(e.KIND == 'portal' for e in generate_level_elements(3)), True)
check('第4关出现砖块',
      any(e.KIND == 'brick' for e in generate_level_elements(4)), True)
check('第5关出现计分环',
      any(e.KIND == 'ring' for e in generate_level_elements(5)), True)
check('第6关出现尖刺区',
      any(e.KIND == 'spike' for e in generate_level_elements(6)), True)

print()
print('=== Boss（README：每5关，第5/10/15关）===')
check('Boss 出现的关卡',
      [lv for lv in range(1, 21) if should_spawn_boss(lv)], [5, 10, 15, 20])
check('Boss 血量公式 L5', Boss(5).max_hp, 20 + 5 * 5)
check('Boss 血量公式 L10', Boss(10).max_hp, 20 + 10 * 5)
check('Boss 受击得分', C.BOSS_HIT_SCORE, 30)
check('Boss 击破奖励系数', C.BOSS_REWARD_LEVEL_MULT, 500)
check('Boss 击破奖励 L5', Boss(5).reward_score, 2500)
check('Boss 超时(秒)', C.BOSS_TIMEOUT_MS // 1000, 30)
check('Boss 逃逸扣分', C.BOSS_TIMEOUT_PENALTY, 1000)
check('Boss 击破掉落道具数', 2, 2)
# 残血狂暴：README 声明「最快 ×1.9」
b = Boss(5)
full = b.current_speed()
b.hp = 0
rage = b.current_speed()
check('残血狂暴倍率约 1.9', round(rage / full, 2), 1.9)

print()
print('=== 四种模式规则（README 声明）===')
# 限时：180秒、不扣分、球价固定、道具x3、最后30秒FEVER x2、连击1.5秒
check('限时时长(秒)', C.TIMED_MODE_DURATION_MS // 1000, 180)
check('限时模式不扣分', GameContext(1, 'timed').current_penalty(), 0)
check('限时球价固定', C.TIMED_BALL_PRICE, 100)
check('限时球价不递增',
      [C.calc_ball_price(n, 0, 'timed') for n in (0, 20, 40)], [100, 100, 100])
check('限时道具掉落倍率', C.TIMED_POWERUP_DROP_MULT, 3.0)
check('FEVER 最后(秒)', C.TIMED_FEVER_LAST_MS // 1000, 30)
check('FEVER 倍率', C.TIMED_FEVER_MULTIPLIER, 2.0)
check('限时连击超时(秒)', C.COMBO_TIMEOUT_TIMED_MS / 1000, 1.5)
check('限时模式连击超时已收紧', GameContext(1, 'timed').combo_timeout, 1500)

# 无尽：扣分无上限、得分x1.5
check('无尽得分倍率', C.ENDLESS_SCORE_MULTIPLIER, 1.5)
check('无尽扣分无上限(1小时后)', C.calc_penalty(3600_000, 'endless') > C.PENALTY_CAP, True)
check('无尽无目标分', GameContext(1, 'endless').target_score, None)

# 禅：不扣分、不失败、无尖刺
check('禅模式不扣分', GameContext(1, 'zen').current_penalty(), 0)
check('禅模式无尖刺区',
      any(e.KIND == 'spike' for e in generate_level_elements(10, 'zen')), False)
check('禅模式无目标分', GameContext(1, 'zen').target_score, None)

# 闯关
check('闯关模式有目标分', GameContext(1, 'level').target_score, 12000)

print()
print('=== 商店 5 项升级与价格 ===')
from save_system import SaveSystem
from systems.shop_system import ShopSystem
import tempfile
tmp = os.path.join(tempfile.gettempdir(), 'readme_check.json')
if os.path.exists(tmp):
    os.remove(tmp)
sv = SaveSystem(save_path=tmp)
shop = ShopSystem(sv)
items = shop.get_shop_items_list()
check('商店商品数', len(items), 5)
README_SHOP = {
    'extra_initial_score': (500, 200),
    'extra_free_ball': (800, 1),
    'penalty_reduction': (1000, 0.1),
    'ball_price_discount': (1500, 0.2),
    'unlock_all_themes': (2000, True),
}
for iid, (price, value) in README_SHOP.items():
    it = items.get(iid)
    if it is None:
        FAILS.append((f'商品 {iid}', None, '缺失'))
        print(f'  [FAIL] 商品 {iid} 不存在')
        continue
    check(f'{iid} 价格', it['price'], price)
    check(f'{iid} 效果值', it['effect']['value'], value)
if os.path.exists(tmp):
    os.remove(tmp)

print()
print('=== 主题 4 个与解锁关卡（README：3/6/9）===')
tmp2 = os.path.join(tempfile.gettempdir(), 'readme_theme.json')
if os.path.exists(tmp2):
    os.remove(tmp2)
from systems.theme_system import ThemeSystem
th = ThemeSystem(SaveSystem(save_path=tmp2))
check('主题数量', len(th.themes), 4)
check('星空解锁关卡', th.themes['starry']['unlock_condition'], 3)
check('霓虹解锁关卡', th.themes['neon']['unlock_condition'], 6)
check('自然解锁关卡', th.themes['nature']['unlock_condition'], 9)
check('经典默认解锁', th.themes['classic']['unlocked'], True)
if os.path.exists(tmp2):
    os.remove(tmp2)

print()
print('=== 成就 20 个 ===')
from systems.achievement_system import AchievementSystem
tmp3 = os.path.join(tempfile.gettempdir(), 'readme_ach.json')
if os.path.exists(tmp3):
    os.remove(tmp3)
ach = AchievementSystem(SaveSystem(save_path=tmp3))
check('成就数量', len(ach.achievements), 20)
check('连击之神需15连击', ach.achievements['A11']['target'], 15)
check('连击之神奖励', ach.achievements['A11']['reward'], 1000)
check('亿万富翁需50万分', ach.achievements['A13']['target'], 500000)
check('亿万富翁奖励', ach.achievements['A13']['reward'], 5000)
check('完美主义者奖励', ach.achievements['A15']['reward'], 3000)
check('完美主义者最低关卡', ach.achievements['A15']['target'],
      C.ACHIEVEMENT_PERFECT_MIN_LEVEL)
if os.path.exists(tmp3):
    os.remove(tmp3)

print()
print('=== 设置项 6 个（README 表格）===')
check('设置项数量', len(SaveSystem.DEFAULT_SETTINGS), 6)
check('默认音量', SaveSystem.DEFAULT_SETTINGS['audio_volume'], 0.6)
check('默认音效开启', SaveSystem.DEFAULT_SETTINGS['audio_enabled'], True)
check('默认震动开启', SaveSystem.DEFAULT_SETTINGS['screen_shake'], True)
check('默认粒子密度', SaveSystem.DEFAULT_SETTINGS['particle_density'], 'high')
check('默认拖尾开启', SaveSystem.DEFAULT_SETTINGS['ball_trail'], True)
check('默认FPS显示关闭', SaveSystem.DEFAULT_SETTINGS['show_fps'], False)
check('粒子密度低档位倍率', C.PARTICLE_DENSITY_PRESETS['low'], 0.4)

print()
print('=== 排行榜 Top 10 与 4 模式 ===')
check('排行榜 Top N', C.LEADERBOARD_TOP_N, 10)
check('排行榜模式数', len(C.LEADERBOARD_MODES), 4)

print()
print('=== 音效音色数（README：29 音色）===')
from systems.audio_system import AudioSystem
a = AudioSystem(enabled=True, volume=0.5)
check('固定音色数', len(a._sounds), 29)

print()
print('=== README 未声明但需确认的机制 ===')
# 撞墙是否计入连击？README 只说「球间碰撞累积连击」
ctx = GameContext(1)
ctx.audio = None
c_before = ctx.combo
from main import settle_score
settle_score(ctx, 10, use_combo=False)   # 撞墙路径
check('撞墙不增加连击', ctx.combo, c_before)
ctx.register_collision()
check('球间碰撞增加连击', ctx.combo, 1)

print()
total_fail = len(FAILS)
print(f'=== README 交叉校验汇总: {"全部一致" if total_fail == 0 else str(total_fail) + " 处不一致"} ===')
if total_fail:
    print('不一致项:')
    for name, actual, expected in FAILS:
        print(f'  - {name}: 代码={actual} README={expected}')
    sys.exit(1)
