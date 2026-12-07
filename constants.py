"""
弹球游戏 v5.0 - 常量定义模块

包含所有游戏常量、颜色定义和配置参数。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- §4 数值配置全量集中于此，禁止硬编码在逻辑代码中（约束 C4）
- 修复 B18：字体首选顺序调整为含 emoji 支持优先
- load_chinese_font() 保留为兼容包装，内部转发至 FontManager
"""

import pygame
import os

# 初始化pygame（仅用于字体）
pygame.init()

# ==================== 窗口与帧率 ====================
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60

# ==================== 颜色定义 ====================
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
ORANGE = (255, 165, 0)
PURPLE = (128, 0, 128)
GRAY = (128, 128, 128)
LIGHT_BLUE = (173, 216, 230)
DARK_GRAY = (64, 64, 64)
GOLD = (255, 215, 0)
CYAN = (0, 255, 255)
MAGENTA = (255, 0, 255)      # v3.1新增：霓虹主题用
BROWN = (139, 69, 19)        # v3.1新增：自然主题用

# v5.0 新增：UI 与新球种/机关配色
DARK_RED = (150, 20, 20)
LIGHT_GOLD = (255, 235, 150)
NEON_GREEN = (57, 255, 20)
ICE_BLUE = (160, 220, 255)
ELECTRIC = (120, 200, 255)
GHOST_WHITE = (230, 230, 255)
DANGER_RED = (255, 60, 60)
PINK = (255, 100, 255)
UI_PANEL = (24, 28, 40)
UI_PANEL_LIGHT = (40, 46, 64)
UI_BORDER = (90, 100, 130)
UI_TEXT_DIM = (160, 168, 190)


# ==================== 字体 ====================
# 修复 B18：原首选 simhei.ttf 不含 emoji 字形，导致 💰🎯❄️ 全显示为方框。
# 实际渲染请优先使用 ui/font_manager.FontManager（带缓存 + emoji 混排）。
CHINESE_FONT_PATHS = [
    'C:/Windows/Fonts/msyh.ttc',        # 微软雅黑，优先（观感更好）
    'C:/Windows/Fonts/msyh.ttf',
    'C:/Windows/Fonts/simhei.ttf',      # 黑体
    'C:/Windows/Fonts/simkai.ttf',      # 楷体
    'C:/Windows/Fonts/simsun.ttc',      # 宋体
    'C:/Windows/Fonts/hpsimplifiedhans-regular.ttf',
]


def load_chinese_font(size):
    """加载中文字体（兼容包装）

    v5.0 起内部转发至 FontManager 以复用缓存，避免每帧重建字体对象。
    保留此函数仅为兼容既有调用点。
    """
    try:
        from ui.font_manager import FontManager
        return FontManager.get(size)
    except Exception:
        pass

    # 回退：直接按路径加载
    for font_path in CHINESE_FONT_PATHS:
        if os.path.exists(font_path):
            try:
                return pygame.font.Font(font_path, size)
            except Exception:
                continue
    return pygame.font.Font(None, size)


# ==================================================================
# v5.0 数值配置（方案文档 §4）
# 所有平衡性数值集中于此，逻辑代码禁止硬编码
# ==================================================================

# ---------- 得分与连击（T1.2）----------
# 连击倍率表：{达到该连击数: 倍率}，取不超过当前连击的最大档位
SCORE_MULTIPLIER_BY_COMBO = {
    0: 1.0,
    3: 1.2,      # v4.0.5: 1.1
    5: 1.5,      # v4.0.5: 1.3
    8: 2.0,      # v4.0.5: 1.6
    12: 2.5,     # 新增档位
    20: 3.0,     # 新增顶档
}
COMBO_TIERS = sorted(SCORE_MULTIPLIER_BY_COMBO.keys())
# 连击档位跃迁时触发 combo_up 音效
COMBO_SOUND_TIERS = (3, 5, 8, 12, 20)
COMBO_TIMEOUT_MS = 2000           # 2 秒内无碰撞则连击中断
COMBO_TIMEOUT_TIMED_MS = 1500     # 限时模式收紧至 1.5 秒，提高操作要求

# ---------- 扣分曲线（T1.2）----------
BASE_PENALTY = 25                 # v4.0.5: 30
PENALTY_GROWTH_INTERVAL = 90_000  # ms，v4.0.5: 120_000
PENALTY_GROWTH_STEP = 25          # v4.0.5: 40
PENALTY_CAP = 200                 # ★ 新增硬上限，杜绝「必然死局」

# 无尽模式：扣分无上限，制造必然终局
ENDLESS_BASE_PENALTY = 20
ENDLESS_GROWTH_INTERVAL = 45_000
ENDLESS_GROWTH_STEP = 15
ENDLESS_PENALTY_CAP = None
ENDLESS_SCORE_MULTIPLIER = 1.5    # 补偿无目标分的动力缺失

# 限时模式
TIMED_MODE_DURATION_MS = 180_000  # 180 秒
TIMED_BALL_PRICE = 100            # 固定价，不递增，鼓励激进扩张
TIMED_POWERUP_DROP_MULT = 3.0     # 道具掉落率 ×3
TIMED_FEVER_LAST_MS = 30_000      # 最后 30 秒 FEVER TIME
TIMED_FEVER_MULTIPLIER = 2.0

# ---------- 关卡与目标分（T1.2）----------
TARGET_BASE = 12000               # v4.0.5: 15000
TARGET_STEP = 18000               # v4.0.5: 25000
BOSS_EVERY_N_LEVELS = 5           # 每 5 关出现 Boss

# 障碍物数量曲线（修复 B16：原 min(2, (level-1)//2) 永久封顶 2 个）
OBSTACLE_MAX_COUNT = 6
OBSTACLE_LEVEL_DIVISOR = 3

# ---------- 资源与放球（T1.2）----------
INITIAL_SCORE = 400
FREE_BALLS = 3
BALL_PRICE_BASE = 100             # v4.0.5: 120
BALL_PRICE_STEP = 120             # v4.0.5: 150
BALL_PRICE_STEP_INTERVAL = 8      # 每放 8 个付费球涨价一次
LOW_SCORE_BALL_REMOVE_THRESHOLD = 100   # 低于此分数时删除一个球
DANGER_SCORE_THRESHOLD = 300            # 低于此分数触发危险警告

# ---------- 道具（T1.3）----------
POWERUP_DROP_CHANCE = 0.02        # 每次球间碰撞 2%（修复 B10：原 0.005 实际仅 0.5%）
POWERUP_DROP_CHANCE_BOMB = 0.60   # 炸弹球爆炸掉落率
POWERUP_LIFETIME_MS = 8000        # 道具存在时间，超时消失
DOUBLE_SCORE_USES = 10            # 积分加倍可用次数（撞墙与碰撞共用同一额度）
DOUBLE_SCORE_MULTIPLIER = 1.5
PRECISION_STRIKE_MULTIPLIER = 5.0
PRECISION_STRIKE_CHARGES = 1
RAINBOW_RAIN_CHARGES = 5
SUPER_BOMB_VICTIM_COUNT = 3       # 清除最慢的 3 个球
SUPER_BOMB_SCORE_EACH = 50
TIME_REWIND_BALL_COUNT = 2        # 恢复最近删除的 2 个球
TIME_REWIND_SNAPSHOT_LIMIT = 10   # 快照队列上限
SPEED_BOOST_MULTIPLIER = 1.5
GLOBAL_MAGNET_FORCE = 0.08        # 强力磁铁道具的互吸力（弱于磁铁球）
FREEZE_SLOW_FACTOR = 0.6          # 冰冻球：被命中球速 ×0.6
FREEZE_SLOW_DURATION_MS = 2000
FREEZE_BONUS_MULTIPLIER = 1.3     # 被减速球碰撞得分 ×1.3（风险换收益）
ICE_BALL_RANGE = 120              # 冰冻球作用半径

# ---------- 物理（T1.7）----------
MAX_BALL_SPEED = 14.0
MIN_BALL_SPEED = 2.0
WALL_HIT_COOLDOWN_MS = 150        # 修复 B08：墙壁碰撞计分冷却
OBSTACLE_HIT_COOLDOWN_MS = 300
OBSTACLE_HIT_SCORE = 12           # 撞击移动挡板得分（约束 C4：禁止硬编码在逻辑中）
MAX_BALLS_ON_FIELD = 60           # 分裂球防失控硬上限
MAGNET_FORCE = 0.30               # 磁铁球互吸力
MAGNET_RANGE = 200

# 分裂球（T3.1）
SPLIT_GENERATION_LIMIT = 2        # generation >= 此值不再分裂
SPLIT_CHILD_RADIUS_FACTOR = 0.6
SPLIT_CHILD_SCORE_FACTOR = 0.6

# 炸弹球（约束 C4：原硬编码在 main.py 逻辑中，现集中于此）
BOMB_EXPLOSION_RANGE = 150        # 爆炸作用半径
BOMB_VICTIM_COUNT = 3             # 清除最近的 N 个球
BOMB_VICTIM_SCORE = 35            # 每清除一个球的得分

# 闪电球（T3.1）
LIGHTNING_CHAIN_COUNT = 3         # 链式跳电目标数
LIGHTNING_CHAIN_SCORE = 18
LIGHTNING_CHAIN_RANGE = 220

# 幽灵球（T3.1）
GHOST_SCORE_FACTOR = 1.0

# ---------- Boss（T3.3）----------
BOSS_HP_BASE = 20
BOSS_HP_PER_LEVEL = 5
BOSS_HIT_SCORE = 30
BOSS_SHAKE = 4.0
BOSS_HP_PHASES = (0.75, 0.50, 0.25)   # 每降 25% 发射干扰球
BOSS_REWARD_LEVEL_MULT = 500
BOSS_TIMEOUT_MS = 30_000
BOSS_TIMEOUT_PENALTY = 1000
BOSS_MIN_LEVEL = 5

# ---------- 关卡机关（T3.2）----------
PORTAL_SPEED_PRESERVE = 1.0
BOOST_SPEED_MULTIPLIER = 1.4
BOOST_SCORE_MULTIPLIER = 1.2
BRICK_HP = 3
BRICK_HIT_SCORE = 25
BRICK_BREAK_SCORE = 150
BRICK_DROP_CHANCE = 0.30
SPIKE_SCORE_MULTIPLIER = 2.5
SCORE_RING_VALUE = 80
SCORE_RING_MOVE_INTERVAL_MS = 4000

# ---------- 表现层（Phase 2）----------
SHAKE_DECAY = 0.88
SHAKE_MAX = 22.0
SHAKE_WALL = 1.0
SHAKE_COLLISION_BASE = 1.5
SHAKE_COLLISION_PER_COMBO = 0.15
SHAKE_COLLISION_CAP = 6.0
SHAKE_OBSTACLE = 2.5
SHAKE_EXPLODE = 12.0
SHAKE_SUPER_BOMB = 16.0
SHAKE_BOSS_DEAD = 20.0
SHAKE_LEVELUP = 8.0

HITSTOP_FRAMES_BIG = 4
HITSTOP_FRAMES_SMALL = 2

TRAIL_LENGTH = 8
TRAIL_MIN_SPEED = 5.0             # 低于此速度不绘制拖尾（兼顾观感与性能）

# 连击视觉档位
COMBO_GLOW_TIERS = {
    3: 4,      # 淡金光晕半径增量
    5: 7,
    8: 8,      # 颜色随时间循环 + 金色拖尾
    12: 11,    # 背景脉动光效
    20: 14,    # MAX COMBO 横幅 + 粒子翻倍
}

# 粒子密度档位（设置菜单）
PARTICLE_DENSITY_PRESETS = {
    'low': 0.4,
    'medium': 0.7,
    'high': 1.0,
}

# 低分警告
DANGER_PULSE_HZ = 1.0
DANGER_CRITICAL_PULSE_HZ = 2.0
DANGER_CRITICAL_SCORE = 100
HEARTBEAT_INTERVAL_MS = 1000

# 目标分进度条里程碑
PROGRESS_MILESTONES = (0.5, 0.8, 1.0)

# ---------- 音频（T0.2）----------
AUDIO_SAMPLE_RATE = 44100
AUDIO_DEFAULT_VOLUME = 0.6
AUDIO_DEDUP_MS = 25
COMBO_PITCH_CAP_HZ = 1760.0       # A6 封顶
AUDIO_COMBO_PRELOAD = 25          # 启动时预生成的连击音高数

# ---------- 成就（T1.5）----------
# A15「完美主义者」需零损失通关的最低关卡（修复白送问题）
ACHIEVEMENT_PERFECT_MIN_LEVEL = 3
# 成就横幅
ACHIEVEMENT_BANNER_HOLD_MS = 2500
ACHIEVEMENT_BANNER_QUEUE_GAP_MS = 800

# ---------- 商店（T1.4）----------
COIN_PER_SCORE = 100              # 每 100 分获得 1 金币

# ---------- 排行榜（T4.4）----------
LEADERBOARD_TOP_N = 10
LEADERBOARD_MODES = ('level', 'endless', 'timed', 'zen')

# ---------- 存档 ----------
SAVE_FILE_NAME = 'save_data.json'


def calc_target_score(level, mode='level'):
    """计算目标分数

    无尽/禅模式无目标分，返回 None。
    限时模式无目标分（比分数高低），返回 None。
    """
    if mode in ('endless', 'zen', 'timed'):
        return None
    return TARGET_BASE + (level - 1) * TARGET_STEP


def calc_ball_price(paid_count, discount=0.0, mode='level'):
    """计算放球价格

    Args:
        paid_count: 已放置的付费球数量
        discount: 商店「球价格折扣」比例（0~1）
        mode: 限时模式使用固定价格且不递增
    """
    if mode == 'timed':
        base = TIMED_BALL_PRICE
    else:
        base = BALL_PRICE_BASE + (paid_count // BALL_PRICE_STEP_INTERVAL) * BALL_PRICE_STEP
    return max(1, int(base * (1.0 - max(0.0, min(0.9, discount)))))


def calc_penalty(elapsed_ms, mode='level'):
    """计算当前每秒扣分（含增长与上限）

    修复 T1.2：扣分设硬上限，保证任何时刻理论上仍可翻盘。
    无尽模式无上限，制造必然终局。

    限时冲刺（timed）与禅模式（zen）**不扣分**（方案 T4.3 / 禅模式定义）。
    此前这两种模式落入 else 分支拿到 BASE_PENALTY，属真实缺陷：
    限时模式被设计为「纯输出竞赛」，扣分会让 180 秒内的收益被无谓抵消。
    """
    if mode in ('timed', 'zen'):
        return 0

    if mode == 'endless':
        base = ENDLESS_BASE_PENALTY
        interval = ENDLESS_GROWTH_INTERVAL
        step = ENDLESS_GROWTH_STEP
        cap = ENDLESS_PENALTY_CAP
    else:
        base = BASE_PENALTY
        interval = PENALTY_GROWTH_INTERVAL
        step = PENALTY_GROWTH_STEP
        cap = PENALTY_CAP

    growth = int(max(0, elapsed_ms) // interval) * step
    penalty = base + growth
    if cap is not None:
        penalty = min(penalty, cap)
    return penalty


def get_combo_multiplier(combo):
    """按连击数取倍率（取不超过当前连击的最大档位）"""
    mult = 1.0
    for tier in COMBO_TIERS:
        if combo >= tier:
            mult = SCORE_MULTIPLIER_BY_COMBO[tier]
        else:
            break
    return mult


def calc_obstacle_count(level, has_boss=False):
    """计算障碍物数量（修复 B16：原实现永久封顶 2 个）"""
    if has_boss:
        # Boss 关卡减少普通障碍物，给 Boss 留出活动空间
        return max(0, min(1 + level // OBSTACLE_LEVEL_DIVISOR, OBSTACLE_MAX_COUNT) - 2)
    return min(1 + level // OBSTACLE_LEVEL_DIVISOR, OBSTACLE_MAX_COUNT)
