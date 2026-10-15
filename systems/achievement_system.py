"""
弹球游戏 v5.0 - 成就系统模块

追踪和解锁玩家成就（20 个成就）。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- T1.5 修复 B06：update() 原先被 main.py 只传 4 个位置参数，导致
  powerups_collected / ball_lost 恒为默认值 → A10「道具收集者」永远无法解锁。
  现改为关键字调用，并区分「累计值」与「本帧增量」。
- T1.5 修复 A15「完美主义者」开局白送：
  原条件 `level >= 1 and balls_lost == 0` 在游戏第一帧即恒真。
  现改为仅在**通关时**由 check_clear_achievements() 显式判定，
  且要求通关 ACHIEVEMENT_PERFECT_MIN_LEVEL 关以上才有含金量。
- T1.5 同类修复 A01「初出茅庐」：描述为"完成第1关"，但原条件
  `level >= 1` 在开局即解锁。现改为通关第 1 关才解锁。
- T1.5 成就奖励真实发放：新增 pending_rewards，由 main.py 领取后加入当局分数。
  原实现 reward 只写入存档，从未加到分数上。
- 重构为**数据驱动**：条件表 + 统一判定器，替代原 20 层 elif 链，
  新增成就只需加一行配置。
- 新增 A16-A20 五个成就，配合 v5.0 新内容（新模式、精准打击、商店全收集）。
"""

from constants import ACHIEVEMENT_PERFECT_MIN_LEVEL


# ----------------------------------------------------------------------
# 成就配置表
#
# condition 取值：
#   'clear_level'      target=关卡数，需通关该关（由 check_clear_achievements 触发）
#   'max_combo'        target=连击数
#   'max_balls'        target=场上球数
#   'score'            target=单局积分
#   'powerups'         target=单局收集道具数
#   'precision_big'    target=单次得分，需用精准打击达成
#   'endless_time'     target=无尽模式生存秒数
#   'timed_score'      target=限时模式单局得分
#   'shop_all'         target=1，需买齐全部商店升级
#   'no_ball_lost'     target=关卡数，需零损失通关该关以上
# ----------------------------------------------------------------------
def _build_achievements():
    return {
        # ---------- 基础成就 ----------
        'A01': {'name': '初出茅庐', 'icon': '🎯', 'condition': 'clear_level',
                'target': 1, 'reward': 0, 'description': '通关第 1 关',
                'tier': '基础'},
        'A02': {'name': '连击新手', 'icon': '🔥', 'condition': 'max_combo',
                'target': 5, 'reward': 200, 'description': '达到 5 连击',
                'tier': '基础'},
        'A03': {'name': '球海战术', 'icon': '⚡', 'condition': 'max_balls',
                'target': 15, 'reward': 500, 'description': '场上同时有 15 个球',
                'tier': '基础'},
        'A04': {'name': '财富自由', 'icon': '💰', 'condition': 'score',
                'target': 30000, 'reward': 1000, 'description': '单局积分超过 30,000',
                'tier': '基础'},
        'A05': {'name': '关卡达人', 'icon': '🏆', 'condition': 'clear_level',
                'target': 5, 'reward': 0, 'description': '通关第 5 关',
                'tier': '基础'},

        # ---------- 进阶成就 ----------
        'A06': {'name': '连击大师', 'icon': '🌟', 'condition': 'max_combo',
                'target': 10, 'reward': 500, 'description': '达到 10 连击',
                'tier': '进阶'},
        'A07': {'name': '超级球海', 'icon': '💫', 'condition': 'max_balls',
                'target': 25, 'reward': 1000, 'description': '场上同时有 25 个球',
                'tier': '进阶'},
        'A08': {'name': '百万富翁', 'icon': '💎', 'condition': 'score',
                'target': 100000, 'reward': 2000, 'description': '单局积分超过 100,000',
                'tier': '进阶'},
        'A09': {'name': '关卡专家', 'icon': '👑', 'condition': 'clear_level',
                'target': 10, 'reward': 0, 'description': '通关第 10 关',
                'tier': '进阶'},
        'A10': {'name': '道具收集者', 'icon': '🎁', 'condition': 'powerups',
                'target': 20, 'reward': 300, 'description': '单局收集 20 个道具',
                'tier': '进阶'},

        # ---------- 高级成就 ----------
        'A11': {'name': '连击之神', 'icon': '⚡', 'condition': 'max_combo',
                'target': 15, 'reward': 1000, 'description': '达到 15 连击',
                'tier': '高级'},
        'A12': {'name': '终极球海', 'icon': '🌊', 'condition': 'max_balls',
                'target': 40, 'reward': 2000, 'description': '场上同时有 40 个球',
                'tier': '高级'},
        'A13': {'name': '亿万富翁', 'icon': '🏅', 'condition': 'score',
                'target': 500000, 'reward': 5000, 'description': '单局积分超过 500,000',
                'tier': '高级'},
        'A14': {'name': '传奇玩家', 'icon': '🎖️', 'condition': 'clear_level',
                'target': 20, 'reward': 0, 'description': '通关第 20 关',
                'tier': '高级'},
        'A15': {'name': '完美主义者', 'icon': '✨', 'condition': 'no_ball_lost',
                'target': ACHIEVEMENT_PERFECT_MIN_LEVEL, 'reward': 3000,
                'description': f'零损失通关第 {ACHIEVEMENT_PERFECT_MIN_LEVEL} 关以上',
                'tier': '高级'},

        # ---------- v5.0 新增成就（T1.5）----------
        'A16': {'name': '道具大师', 'icon': '🎊', 'condition': 'powerups',
                'target': 40, 'reward': 3000, 'description': '单局收集 40 个道具',
                'tier': 'v5.0'},
        'A17': {'name': '精准射手', 'icon': '🎯', 'condition': 'precision_big',
                'target': 500, 'reward': 2000,
                'description': '用精准打击单次获得 500+ 分',
                'tier': 'v5.0'},
        'A18': {'name': '生存专家', 'icon': '⏳', 'condition': 'endless_time',
                'target': 300, 'reward': 3000,
                'description': '无尽模式坚持 5 分钟', 'tier': 'v5.0'},
        'A19': {'name': '速度之王', 'icon': '⚡', 'condition': 'timed_score',
                'target': 50000, 'reward': 3000,
                'description': '限时冲刺单局 50,000 分', 'tier': 'v5.0'},
        'A20': {'name': '收藏家', 'icon': '🛒', 'condition': 'shop_all',
                'target': 1, 'reward': 5000,
                'description': '买齐商店全部升级', 'tier': 'v5.0'},
    }


class AchievementSystem:
    """成就系统 - 追踪和解锁成就"""

    def __init__(self, save_system):
        self.save_system = save_system
        self.achievements = _build_achievements()

        # 补齐运行时字段（配置表中不含 unlocked，从存档加载）
        for ach in self.achievements.values():
            ach.setdefault('unlocked', False)

        # 从存档加载已解锁状态
        saved = save_system.get_achievements()
        for ach_id, ach_data in saved.items():
            if ach_id in self.achievements:
                self.achievements[ach_id]['unlocked'] = bool(
                    ach_data.get('unlocked', False))

        # ---------- 本局进度追踪 ----------
        self.max_combo = 0
        self.max_balls = 0
        self.total_powerups = 0        # 单局累计道具数
        self.balls_lost = 0            # 单局累计损失球数
        self.best_precision_score = 0  # 精准打击单次最高得分
        self.best_endless_seconds = 0  # 无尽模式最长生存秒数
        self.best_timed_score = 0      # 限时模式最高得分
        self.shop_completed = False    # 是否买齐全部升级
        self.cleared_levels = set()    # 本局通关过的关卡

        # ---------- 待发放奖励（由 main.py 领取）----------
        self.pending_rewards = []      # [(ach_id, reward), ...]

    # ------------------------------------------------------------------
    # 重置（新一局开始时调用，避免跨局累计）
    # ------------------------------------------------------------------
    def reset_session(self):
        """重置单局进度（不影响已解锁成就）"""
        self.max_combo = 0
        self.max_balls = 0
        self.total_powerups = 0
        self.balls_lost = 0
        self.best_precision_score = 0
        self.best_endless_seconds = 0
        self.best_timed_score = 0
        self.cleared_levels = set()
        self.pending_rewards = []

    # ------------------------------------------------------------------
    # 进度更新
    # ------------------------------------------------------------------
    def update(self, level=1, score=0, combo=0, balls_count=0,
               powerups_collected=0, ball_lost=0, mode='level',
               elapsed_seconds=0, precision_score=0, shop_completed=False):
        """更新成就进度（每帧调用）

        修复 B06：原先 main.py 只传 4 个位置参数，powerups_collected 与
        ball_lost 恒为默认值 0/False，导致 A10 永远无法解锁、A15 白送。
        现全部改为关键字参数，语义明确。

        Args:
            level: 当前关卡
            score: 当前分数
            combo: 当前连击数
            balls_count: 当前场上球数
            powerups_collected: **本帧增量**（非累计值），内部累加
            ball_lost: **本帧增量**（丢失球数），内部累加
            mode: 当前游戏模式
            elapsed_seconds: 本局已进行秒数（无尽模式成就用）
            precision_score: 本帧精准打击单次得分（>0 时记录）
            shop_completed: 是否已买齐全部商店升级
        """
        self.max_combo = max(self.max_combo, combo)
        self.max_balls = max(self.max_balls, balls_count)
        self.total_powerups += int(powerups_collected or 0)
        self.balls_lost += int(ball_lost or 0)

        if precision_score:
            self.best_precision_score = max(self.best_precision_score,
                                            int(precision_score))
        if mode == 'endless':
            self.best_endless_seconds = max(self.best_endless_seconds,
                                            int(elapsed_seconds))
        if mode == 'timed':
            self.best_timed_score = max(self.best_timed_score, int(score))
        self.shop_completed = bool(shop_completed)

        return self._evaluate(level, score)

    def record_clear(self, level):
        """记录通关（由 main.py 在通关分支调用）"""
        self.cleared_levels.add(int(level))

    def check_clear_achievements(self, level, balls_lost=None):
        """通关时调用，判定「通关类」成就

        修复 A15 白送：原实现把 no_ball_lost 放在每帧 update 中，
        条件 `level >= 1 and balls_lost == 0` 在第一帧即恒真。
        现改为只在通关时判定，且要求关卡 >= ACHIEVEMENT_PERFECT_MIN_LEVEL。

        Args:
            level: 通关的关卡
            balls_lost: 本局损失球数，None 表示使用内部累计值
        """
        if balls_lost is None:
            balls_lost = self.balls_lost
        self.record_clear(level)

        newly = []
        for ach_id, ach in self.achievements.items():
            if ach['unlocked']:
                continue
            cond = ach['condition']

            if cond == 'clear_level' and level >= ach['target']:
                newly.append(self._unlock(ach_id, progress=level))
            elif (cond == 'no_ball_lost'
                  and level >= max(ach['target'], ACHIEVEMENT_PERFECT_MIN_LEVEL)
                  and balls_lost == 0):
                newly.append(self._unlock(ach_id, progress=level))

        return [a for a in newly if a]

    # ------------------------------------------------------------------
    # 判定器（数据驱动）
    # ------------------------------------------------------------------
    def _evaluate(self, level, score):
        """评估所有非通关类成就"""
        newly = []
        for ach_id, ach in self.achievements.items():
            if ach['unlocked']:
                continue

            cond = ach['condition']
            target = ach['target']
            progress = 0
            hit = False

            if cond == 'max_combo':
                hit = self.max_combo >= target
                progress = self.max_combo
            elif cond == 'max_balls':
                hit = self.max_balls >= target
                progress = self.max_balls
            elif cond == 'score':
                hit = score >= target
                progress = score
            elif cond == 'powerups':
                hit = self.total_powerups >= target
                progress = self.total_powerups
            elif cond == 'precision_big':
                hit = self.best_precision_score >= target
                progress = self.best_precision_score
            elif cond == 'endless_time':
                hit = self.best_endless_seconds >= target
                progress = self.best_endless_seconds
            elif cond == 'timed_score':
                hit = self.best_timed_score >= target
                progress = self.best_timed_score
            elif cond == 'shop_all':
                hit = self.shop_completed
                progress = 1 if hit else 0
            # 'clear_level' 与 'no_ball_lost' 由 check_clear_achievements 处理
            elif cond in ('clear_level', 'no_ball_lost'):
                continue

            if hit:
                unlocked = self._unlock(ach_id, progress)
                if unlocked:
                    newly.append(unlocked)

        return newly

    def _unlock(self, ach_id, progress=0):
        """解锁成就并登记待发放奖励

        Returns:
            dict | None: 成就信息（含 reward），已解锁过则返回 None
        """
        ach = self.achievements.get(ach_id)
        if ach is None or ach['unlocked']:
            return None

        ach['unlocked'] = True
        reward = int(ach.get('reward', 0))

        # 写入存档（unlock_achievement 内部已防重复）
        self.save_system.unlock_achievement(ach_id, progress, reward)

        # 登记奖励，由 main.py 领取后加入当局分数（T1.5）
        if reward > 0:
            self.pending_rewards.append((ach_id, reward))

        return dict(ach, id=ach_id, progress=progress, reward=reward)

    # ------------------------------------------------------------------
    # 奖励领取
    # ------------------------------------------------------------------
    def take_pending_rewards(self):
        """取出并清空待发放奖励

        Returns:
            list: [(ach_id, reward), ...]
        """
        rewards = self.pending_rewards
        self.pending_rewards = []
        return rewards

    def total_pending_reward(self):
        return sum(r for _, r in self.pending_rewards)

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def get_completion_rate(self):
        """获取完成度（%）"""
        if not self.achievements:
            return 0.0
        unlocked = sum(1 for a in self.achievements.values() if a['unlocked'])
        return unlocked / len(self.achievements) * 100

    def get_achievement_list(self):
        """获取成就列表（用于 UI 显示）"""
        return self.achievements

    def get_progress(self, ach_id, current_score=0):
        """获取单个成就的进度比例（0~1），用于 UI 进度条"""
        ach = self.achievements.get(ach_id)
        if ach is None:
            return 1.0
        if ach['unlocked']:
            return 1.0
        cond = ach['condition']
        target = max(1, ach['target'])
        if cond == 'max_combo':
            cur = self.max_combo
        elif cond == 'max_balls':
            cur = self.max_balls
        elif cond == 'score':
            cur = current_score
        elif cond == 'powerups':
            cur = self.total_powerups
        elif cond == 'precision_big':
            cur = self.best_precision_score
        elif cond == 'endless_time':
            cur = self.best_endless_seconds
        elif cond == 'timed_score':
            cur = self.best_timed_score
        elif cond == 'shop_all':
            cur = 1 if self.shop_completed else 0
        elif cond == 'clear_level':
            cur = max(self.cleared_levels) if self.cleared_levels else 0
        else:
            cur = 0
        return max(0.0, min(1.0, cur / target))

    def get_tiers(self):
        """按 tier 分组返回成就，便于 UI 分页展示"""
        groups = {}
        for ach_id, ach in self.achievements.items():
            groups.setdefault(ach.get('tier', '其他'), []).append((ach_id, ach))
        return groups
