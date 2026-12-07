"""
弹球游戏 v5.0 - 游戏上下文对象

T0.3：将单局游戏的全部可变状态收敛为一个对象。

重构动机：
原 main() 函数内维护 25+ 个局部状态变量，draw_ui() 需要 16 个位置参数，
新增任何机制都要改动大量函数签名。引入 GameContext 后：
- draw_ui(ctx) 一个参数替代 16 个
- 道具过期判断统一走 is_active()（修复 B04 保护罩永久生效）
- 连击/扣分/商店升级等派生值集中计算，避免各处硬编码（约束 C4）

同时承载 Phase 2 的打击感状态（震动、击中停顿、特效队列）。
"""

import math
import random
import pygame

from constants import *


class SessionStats:
    """单局统计数据（用于存档、成就与统计界面）"""

    def __init__(self):
        self.total_collisions = 0        # 球间碰撞次数
        self.obstacle_hits = 0           # 撞障碍物次数
        self.powerups_collected = 0      # 拾取道具数
        self.bomb_kills = 0              # 炸弹球击杀数
        self.balls_placed = 0            # 放置球总数
        self.balls_lost = 0              # 因低分被删除的球数
        self.max_combo = 0               # 最高连击
        self.max_balls = 0               # 场上最多球数
        self.highest_single_score = 0    # 单次碰撞最高得分
        self.session_time_ms = 0         # 单局时长

        # 每帧增量，供成就系统按帧消费（修复 B06 参数恒为默认值）
        self.frame_powerups = 0
        self.frame_balls_lost = 0

        # v5.0 新增：分球种统计（统计界面的球种占比图）
        self.ball_type_counts = {}

    def consume_frame_deltas(self):
        """取出并清零本帧增量"""
        p, b = self.frame_powerups, self.frame_balls_lost
        self.frame_powerups = 0
        self.frame_balls_lost = 0
        return p, b

    def record_ball_type(self, ball_type):
        self.ball_type_counts[ball_type] = self.ball_type_counts.get(ball_type, 0) + 1

    def as_dict(self):
        return {
            'collisions': self.total_collisions,
            'obstacle_hits': self.obstacle_hits,
            'powerups_collected': self.powerups_collected,
            'bomb_kills': self.bomb_kills,
            'balls_placed': self.balls_placed,
            'balls_lost': self.balls_lost,
            'max_combo': self.max_combo,
            'max_balls': self.max_balls,
            'highest_single_score': self.highest_single_score,
            'session_time_ms': self.session_time_ms,
            'ball_type_counts': dict(self.ball_type_counts),
        }


class ScreenShake:
    """屏幕震动（T2.1）

    实现方式：所有游戏内容绘制到 render_surface，
    最后 screen.blit(render_surface, shake.offset)，
    避免改动所有绘制坐标。
    """

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.intensity = 0.0
        self.offset = (0, 0)

    def trigger(self, amount):
        """叠加震动强度（封顶 SHAKE_MAX，防止晕眩）"""
        if not self.enabled:
            return
        self.intensity = min(self.intensity + amount, SHAKE_MAX)

    def update(self):
        if not self.enabled:
            self.offset = (0, 0)
            return
        if self.intensity > 0.3:
            self.offset = (random.uniform(-self.intensity, self.intensity),
                           random.uniform(-self.intensity, self.intensity))
            self.intensity *= SHAKE_DECAY
        else:
            self.intensity = 0.0
            self.offset = (0, 0)

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        if not self.enabled:
            self.intensity = 0.0
            self.offset = (0, 0)


class GameContext:
    """单局游戏的全部运行时状态"""

    # 模式中文名（UI 展示用）
    MODE_NAMES = {
        'level': '闯关模式',
        'endless': '无尽模式',
        'timed': '限时冲刺',
        'zen': '禅模式',
    }

    def __init__(self, level=1, mode='level', upgrades=None, settings=None):
        self.level = max(1, int(level))
        self.mode = mode if mode in self.MODE_NAMES else 'level'
        self.upgrades = dict(upgrades or {})
        self.settings = dict(settings or {})

        # ---------- 计分 ----------
        self.score = INITIAL_SCORE + int(self.upgrades.get('initial_score_bonus', 0))
        self.target_score = calc_target_score(self.level, self.mode)

        # ---------- 球与资源 ----------
        self.balls = []
        self.free_balls = FREE_BALLS + int(self.upgrades.get('free_ball_bonus', 0))
        self.paid_balls = 0
        self.has_earned_points = False     # 是否曾通过碰撞获得分数

        # ---------- 连击 ----------
        self.combo = 0
        self.combo_multiplier = 1.0
        self.last_collision_time = 0
        self.combo_timeout = (COMBO_TIMEOUT_TIMED_MS if self.mode == 'timed'
                              else COMBO_TIMEOUT_MS)
        self._last_combo_tier = 0

        # ---------- 时间 ----------
        self.elapsed_ms = 0                # 单局已进行时间
        self.second_counter = 0            # 扣分累计（修复 B12：无条件推进）
        self.started_tick = pygame.time.get_ticks()

        # ---------- 道具 ----------
        self.powerups = []                 # 场上待拾取道具
        self.active_powerups = {}          # {type: expire_tick}
        self.double_score_uses = 0         # 积分加倍剩余次数（撞墙/碰撞共用）
        self.rainbow_charges = 0           # 彩虹雨剩余次数
        self.precision_charges = 0         # 精准打击剩余次数
        self.recently_removed = []         # time_rewind 用的球快照

        # ---------- 特效 ----------
        self.particles = []
        self.floating_texts = []
        self.shockwaves = []
        self.flashes = []
        self.arcs = []
        self.shake = ScreenShake(self.settings.get('screen_shake', True))
        self.hitstop_frames = 0
        self.danger_vignette = None        # 由 main 注入 DangerVignette 实例
        self.combo_banner = None
        self.banner_queue = None

        # ---------- 统计 ----------
        self.stats = SessionStats()

        # ---------- 关卡机关 / Boss（Phase 3 注入）----------
        self.obstacles = []
        self.level_elements = []
        self.boss = None

        # ---------- 进度条里程碑（T2.8）----------
        self._reached_milestones = set()

        # ---------- 限时模式 ----------
        self.time_remaining_ms = TIMED_MODE_DURATION_MS if self.mode == 'timed' else None
        self.fever_active = False
        self._fever_triggered = False

        # ---------- 外部系统注入（由 main 在启动时设置）----------
        # T0.3：draw_ui(ctx) 单参数签名要求上下文能访问主题与音频
        self.theme_system = None
        self.audio = None
        self.show_fps = bool(self.settings.get('show_fps', False))
        self.current_fps = 0.0

        # ---------- 结算信息 ----------
        self.coins_earned = 0          # 本局获得的金币（结算界面展示）
        self.personal_best = 0         # 该模式历史最佳（用于「打破纪录」对比）
        self.broke_record = False

    # ==================================================================
    # 模式与升级派生值
    # ==================================================================
    @property
    def mode_name(self):
        return self.MODE_NAMES.get(self.mode, self.mode)

    @property
    def is_zen(self):
        return self.mode == 'zen'

    @property
    def is_no_penalty(self):
        """该模式是否完全不扣分（限时冲刺=纯输出竞赛、禅模式=纯放松）

        作为单一判定源，供 current_penalty() 与 should_apply_penalty() 共用，
        避免两处分支各自遗漏（限时模式曾因此被误扣分）。
        """
        return self.mode in ('zen', 'timed')

    def penalty_reduction(self):
        """商店「扣分减免」比例"""
        return max(0.0, min(0.5, float(self.upgrades.get('penalty_reduction', 0.0))))

    def ball_discount(self):
        """商店「球价格折扣」比例"""
        return max(0.0, min(0.9, float(self.upgrades.get('ball_price_discount', 0.0))))

    def current_penalty(self):
        """当前每秒扣分（含增长、上限、商店减免）"""
        if self.is_no_penalty:
            return 0
        base = calc_penalty(self.elapsed_ms, self.mode)
        return int(base * (1.0 - self.penalty_reduction()))

    def ball_price(self):
        """当前放球价格（含商店折扣、限时模式固定价）"""
        return calc_ball_price(self.paid_balls, self.ball_discount(), self.mode)

    def free_balls_left(self):
        return max(0, self.free_balls - self.stats.balls_placed)

    def can_place_free(self):
        return self.free_balls_left() > 0

    # ==================================================================
    # 道具激活状态（修复 B04：必须比较过期时间，不能只判断键存在）
    # ==================================================================
    def now(self):
        return pygame.time.get_ticks()

    def activate_powerup(self, ptype, duration_ms):
        """激活一个持续型道具；重复拾取则刷新（不叠加）过期时间"""
        self.active_powerups[ptype] = self.now() + max(0, int(duration_ms))

    def is_active(self, ptype):
        """判断道具是否仍在生效期内（惰性清理过期项）"""
        expire = self.active_powerups.get(ptype)
        if expire is None:
            return False
        if self.now() >= expire:
            self.active_powerups.pop(ptype, None)
            return False
        return True

    def purge_expired(self):
        """清理所有过期道具"""
        now = self.now()
        expired = [k for k, v in self.active_powerups.items() if now >= v]
        for k in expired:
            del self.active_powerups[k]
        return expired

    def remaining_seconds(self, ptype):
        """道具剩余秒数（HUD 显示用）"""
        expire = self.active_powerups.get(ptype)
        if expire is None:
            return 0
        return max(0, int((expire - self.now()) / 1000))

    def speed_boost_active(self):
        return self.is_active('speed_boost')

    def global_magnet_active(self):
        return self.is_active('magnet')

    def time_frozen(self):
        return self.is_active('freeze')

    # ==================================================================
    # 连击（T1.1 修复：倍率只作用于本次得分）
    # ==================================================================
    def register_collision(self):
        """登记一次碰撞，推进连击计数

        Returns:
            (combo, multiplier, tier_up) — tier_up 表示连击档位发生跃迁
        """
        now = self.now()
        if now - self.last_collision_time < self.combo_timeout:
            self.combo += 1
        else:
            self.combo = 1
        self.last_collision_time = now

        self.combo_multiplier = get_combo_multiplier(self.combo)
        self.stats.max_combo = max(self.stats.max_combo, self.combo)

        # 检测档位跃迁（用于音效与视觉升级）
        tier = self._current_tier()
        tier_up = tier > self._last_combo_tier and tier in COMBO_SOUND_TIERS
        self._last_combo_tier = tier
        return self.combo, self.combo_multiplier, tier_up

    def _current_tier(self):
        """当前所处的连击档位"""
        tier = 0
        for t in COMBO_TIERS:
            if self.combo >= t:
                tier = t
            else:
                break
        return tier

    def break_combo(self):
        """中断连击（超时或球消失时调用）"""
        self.combo = 0
        self.combo_multiplier = 1.0
        self._last_combo_tier = 0

    def combo_timeout_check(self):
        """检查连击是否已超时"""
        if self.combo > 0 and self.now() - self.last_collision_time >= self.combo_timeout:
            self.break_combo()
            return True
        return False

    def combo_progress(self):
        """连击超时进度条比例（T2.5：1.0 = 满，0 = 即将中断）"""
        if self.combo <= 0:
            return 0.0
        remain = self.combo_timeout - (self.now() - self.last_collision_time)
        return max(0.0, min(1.0, remain / self.combo_timeout))

    def glow_radius(self):
        """当前连击对应的球体光晕半径增量（T2.5）"""
        r = 0
        for tier, radius in COMBO_GLOW_TIERS.items():
            if self.combo >= tier:
                r = radius
        return r

    # ==================================================================
    # 得分结算（T1.1 核心修复）
    # ==================================================================
    def powerup_score_multiplier(self):
        """道具带来的得分倍率（积分加倍 + 精准打击 + FEVER）

        精准打击为一次性消耗，调用方需在结算后自行扣减 charges。
        """
        mult = 1.0
        if self.is_active('double_score'):
            mult *= DOUBLE_SCORE_MULTIPLIER
        if self.precision_charges > 0:
            mult *= PRECISION_STRIKE_MULTIPLIER
        if self.fever_active:
            mult *= TIMED_FEVER_MULTIPLIER
        if self.mode == 'endless':
            mult *= ENDLESS_SCORE_MULTIPLIER
        return mult

    def add_score(self, amount, x=None, y=None, color=None, floating=True):
        """加分（统一入口，便于统计与音效）

        Args:
            amount: 已经计算好倍率的实际得分（**必须是最终值**）
        Returns:
            int: 实际加分值
        """
        amount = int(amount)
        self.score += amount
        if amount > 0:
            self.has_earned_points = True
            self.stats.highest_single_score = max(self.stats.highest_single_score, amount)
            if floating and x is not None:
                self.floating_texts.append(self._make_text(x, y, f"+{amount}", color))
        return amount

    def sub_score(self, amount, x=None, y=None, color=None, floating=True):
        """扣分"""
        amount = int(amount)
        self.score -= amount
        if amount > 0 and floating and x is not None:
            self.floating_texts.append(
                self._make_text(x, y, f"-{amount}", color or DANGER_RED))
        return amount

    def _make_text(self, x, y, text, color=None):
        """延迟导入避免循环依赖"""
        from models.particle import FloatingText
        return FloatingText(x, y, text, color=color or WHITE)

    # ==================================================================
    # 目标分与通关判定
    # ==================================================================
    def progress_ratio(self):
        """目标分完成比例（无目标分的模式返回 None）"""
        if not self.target_score:
            return None
        return max(0.0, min(1.0, self.score / self.target_score))

    def check_milestone(self):
        """检查是否达到新的进度里程碑（T2.8）

        Returns:
            float | None: 新达到的里程碑比例（0.5 / 0.8 / 1.0）
        """
        ratio = self.progress_ratio()
        if ratio is None:
            return None
        for m in PROGRESS_MILESTONES:
            if ratio >= m and m not in self._reached_milestones:
                self._reached_milestones.add(m)
                return m
        return None

    def is_level_cleared(self):
        """是否达到通关条件"""
        if self.target_score is None:
            return False
        return self.score >= self.target_score

    # ==================================================================
    # 限时模式（T4.3）
    # ==================================================================
    def update_timed(self, dt):
        """更新限时模式倒计时与 FEVER 状态

        Returns:
            dict: {'fever_started': bool, 'time_up': bool}
        """
        result = {'fever_started': False, 'time_up': False}
        if self.mode != 'timed' or self.time_remaining_ms is None:
            return result

        self.time_remaining_ms -= dt
        if self.time_remaining_ms <= TIMED_FEVER_LAST_MS and not self._fever_triggered:
            self._fever_triggered = True
            self.fever_active = True
            result['fever_started'] = True
        if self.time_remaining_ms <= 0:
            self.time_remaining_ms = 0
            result['time_up'] = True
        return result

    def remaining_seconds_timed(self):
        if self.time_remaining_ms is None:
            return 0
        return max(0, int(math.ceil(self.time_remaining_ms / 1000)))

    # ==================================================================
    # 球管理
    # ==================================================================
    def ball_count(self):
        return len(self.balls)

    def can_add_ball(self):
        """是否还能继续加球（分裂球防失控，T3.1）"""
        return len(self.balls) < MAX_BALLS_ON_FIELD

    def snapshot_ball(self, ball):
        """记录被删除球的快照，供 time_rewind 恢复"""
        self.recently_removed.append({
            'x': ball.x, 'y': ball.y,
            'dx': ball.dx, 'dy': ball.dy,
            'ball_type': ball.ball_type,
            'radius': ball.radius,
            'generation': getattr(ball, 'generation', 0),
        })
        if len(self.recently_removed) > TIME_REWIND_SNAPSHOT_LIMIT:
            self.recently_removed.pop(0)

    def restore_balls(self, count=TIME_REWIND_BALL_COUNT):
        """从快照恢复最近删除的球

        Returns:
            list: 恢复出的 Ball 对象
        """
        from models.ball import Ball
        restored = []
        for _ in range(min(count, len(self.recently_removed))):
            snap = self.recently_removed.pop()
            ball = Ball(snap['x'], snap['y'], ball_type=snap['ball_type'],
                        generation=snap.get('generation', 0))
            ball.radius = snap['radius']
            ball.dx = snap['dx']
            ball.dy = snap['dy']
            restored.append(ball)
        self.balls.extend(restored)
        return restored

    # ==================================================================
    # 时间推进
    # ==================================================================
    def advance_time(self, dt):
        """推进单局时间与扣分计时器

        修复 B12：计时器**无条件**推进并用减法而非清零，
        避免无球期间累积、恢复后瞬间连扣多分；也避免长时间漂移。

        Returns:
            int: 本帧应当执行的扣分次数（通常为 0 或 1）
        """
        self.elapsed_ms += dt
        self.second_counter += dt
        self.stats.session_time_ms = self.elapsed_ms

        ticks = 0
        while self.second_counter >= 1000:
            self.second_counter -= 1000
            ticks += 1
        return ticks

    def should_apply_penalty(self):
        """当前是否应当扣分（有球、未冻结、非不扣分模式）"""
        if self.is_no_penalty:
            return False
        if self.time_frozen():
            return False
        return bool(self.balls)

    # ==================================================================
    # 击中停顿（T2.2）
    # ==================================================================
    def trigger_hitstop(self, frames):
        self.hitstop_frames = max(self.hitstop_frames, int(frames))

    def consume_hitstop(self):
        """返回本帧是否处于停顿中"""
        if self.hitstop_frames > 0:
            self.hitstop_frames -= 1
            return True
        return False

    # ==================================================================
    # 特效队列
    # ==================================================================
    def add_shake(self, amount):
        self.shake.trigger(amount)

    def add_shockwave(self, x, y, color=WHITE, max_radius=60, lifetime=18,
                      width=3, rings=1):
        from models.particle import Shockwave
        self.shockwaves.append(
            Shockwave(x, y, color, max_radius, lifetime, width, rings))

    def add_flash(self, x, y, radius=20, lifetime=3):
        from models.particle import CollisionFlash
        self.flashes.append(CollisionFlash(x, y, radius, lifetime))

    def add_arc(self, points, color=ELECTRIC, lifetime=6, width=2):
        from models.particle import LightningArc
        self.arcs.append(LightningArc(points, color, lifetime, width))

    def update_effects(self):
        """更新所有特效列表（就地过滤，保持列表对象引用不变）"""
        self.particles[:] = [p for p in self.particles if p.update()]
        self.floating_texts[:] = [ft for ft in self.floating_texts if ft.update()]
        self.shockwaves[:] = [s for s in self.shockwaves if s.update()]
        self.flashes[:] = [f for f in self.flashes if f.update()]
        self.arcs[:] = [a for a in self.arcs if a.update()]
        if self.combo_banner is not None and not self.combo_banner.update():
            self.combo_banner = None
        if self.banner_queue is not None:
            self.banner_queue.update()
        self.shake.update()

    def effect_count(self):
        """当前特效对象总数（性能监控用）"""
        return (len(self.particles) + len(self.floating_texts) +
                len(self.shockwaves) + len(self.flashes) + len(self.arcs))

    # ==================================================================
    # 序列化
    # ==================================================================
    def summary(self):
        """返回本局摘要（存档与结算界面用）"""
        return {
            'level': self.level,
            'mode': self.mode,
            'score': self.score,
            'target_score': self.target_score,
            'cleared': self.is_level_cleared(),
            'session_time': round(self.elapsed_ms / 1000.0, 2),
            'stats': self.stats.as_dict(),
        }
