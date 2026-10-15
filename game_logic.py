"""
弹球游戏 v5.0 - 游戏逻辑模块

包含碰撞检测、障碍物生成等核心游戏逻辑函数。

v5.0 变更（依据 docs/game-design/v5.0迭代执行方案.md）：
- T1.7 修复 B15：弹性碰撞改为**按质量**交换法向速度（质量 ∝ 半径²）。
  原实现假设等质量直接交换速度，导致重球（半径 25-35）与轻球（12-20）
  碰撞表现完全相同，"重球"名不副实。现重球撞轻球 → 轻球被高速弹开、
  重球几乎不动，物理观感与策略深度同步提升。
- T1.7 修复 B16：障碍物数量改用 calc_obstacle_count()。
  原 min(2, (level-1)//2) 永久封顶 2 个，第 4 关后关卡毫无变化。
- 新增零距离保护：两球完全重叠时 distance==0 会导致除零崩溃。
- 碰撞后统一 clamp_speed()，配合 MAX_BALL_SPEED 防止速度失控。
"""

import math
import random
from constants import *


def check_ball_collision(ball1, ball2):
    """检测两个球之间的碰撞并处理反弹

    使用带质量的弹性碰撞公式（质量 ∝ 半径²，即按面积计质量）：
        v1n' = ((m1-m2)*v1n + 2*m2*v2n) / (m1+m2)
        v2n' = ((m2-m1)*v2n + 2*m1*v1n) / (m1+m2)
    切向分量不受影响（无摩擦模型）。

    Returns:
        bool: 是否发生碰撞
    """
    dx = ball2.x - ball1.x
    dy = ball2.y - ball1.y
    distance = math.sqrt(dx ** 2 + dy ** 2)
    min_dist = ball1.radius + ball2.radius

    if distance >= min_dist:
        return False

    # 零距离保护：两球完全重叠时无法定义法线，沿随机方向推开
    if distance < 1e-6:
        angle = random.uniform(0, 2 * math.pi)
        nx, ny = math.cos(angle), math.sin(angle)
        ball1.x -= nx * (min_dist / 2 + 1)
        ball1.y -= ny * (min_dist / 2 + 1)
        ball2.x += nx * (min_dist / 2 + 1)
        ball2.y += ny * (min_dist / 2 + 1)
        # 直接反向法向速度，避免两球黏在一起反复碰撞
        ball1.dx, ball1.dy = -ball1.dx, -ball1.dy
        ball2.dx, ball2.dy = -ball2.dx, -ball2.dy
        return True

    # 法线方向
    nx = dx / distance
    ny = dy / distance

    # 切线方向
    tx = -ny
    ty = nx

    # 分解速度到法线和切线方向
    v1n = ball1.dx * nx + ball1.dy * ny
    v1t = ball1.dx * tx + ball1.dy * ty
    v2n = ball2.dx * nx + ball2.dy * ny
    v2t = ball2.dx * tx + ball2.dy * ty

    # 质量 ∝ 半径²（按面积）
    m1 = float(ball1.radius) ** 2
    m2 = float(ball2.radius) ** 2
    total_mass = m1 + m2

    # 带质量的弹性碰撞
    v1n_new = ((m1 - m2) * v1n + 2 * m2 * v2n) / total_mass
    v2n_new = ((m2 - m1) * v2n + 2 * m1 * v1n) / total_mass

    # 重新组合速度（切向分量保持不变）
    ball1.dx = v1n_new * nx + v1t * tx
    ball1.dy = v1n_new * ny + v1t * ty
    ball2.dx = v2n_new * nx + v2t * tx
    ball2.dy = v2n_new * ny + v2t * ty

    # 分离重叠的球：按质量反比分配位移，重球几乎不动
    overlap = min_dist - distance
    w1 = m2 / total_mass
    w2 = m1 / total_mass
    ball1.x -= overlap * nx * w1 * 2
    ball1.y -= overlap * ny * w1 * 2
    ball2.x += overlap * nx * w2 * 2
    ball2.y += overlap * ny * w2 * 2

    # 速度封顶（修复 B09 的连带保护）
    if hasattr(ball1, 'clamp_speed'):
        ball1.clamp_speed()
    if hasattr(ball2, 'clamp_speed'):
        ball2.clamp_speed()

    return True


def find_nearest_balls(source, balls, count=3, max_range=None, exclude=None):
    """找出距离 source 最近的若干球（炸弹爆炸、闪电跳电共用）

    Args:
        source: 参考球
        balls: 候选球列表
        count: 需要的数量
        max_range: 最大作用范围，None 表示不限
        exclude: 需要排除的球集合

    Returns:
        list: 按距离升序排列的球对象（返回**对象引用**而非索引，
              修复 B14：原实现收集索引后多次 pop 导致索引错位）
    """
    exclude = exclude or set()
    candidates = []
    for b in balls:
        if b is source or id(b) in {id(e) for e in exclude}:
            continue
        dist = math.hypot(b.x - source.x, b.y - source.y)
        if max_range is not None and dist > max_range:
            continue
        candidates.append((dist, b))

    candidates.sort(key=lambda t: t[0])
    return [b for _, b in candidates[:count]]


def generate_obstacles(level, has_boss=False):
    """根据关卡生成障碍物

    修复 B16：原实现 min(2, (level-1)//2) 使障碍物永久封顶 2 个，
    第 4 关之后关卡毫无变化。现改用 calc_obstacle_count() 平滑增长至 6 个，
    且 Boss 关卡主动减少普通障碍物，为 Boss 留出活动空间。

    Args:
        level: 当前关卡数
        has_boss: 本关是否有 Boss

    Returns:
        list: 障碍物列表
    """
    from systems.obstacle_system import MovingObstacle

    obstacles = []
    obstacle_count = calc_obstacle_count(level, has_boss)

    for _ in range(obstacle_count):
        direction = random.choice(['horizontal', 'vertical'])
        x = random.randint(100, WINDOW_WIDTH - 150)
        y = random.randint(100, WINDOW_HEIGHT - 150)
        # 关卡越高移动越快，但设上限避免不可反应
        speed = min(6.0, random.uniform(2, 4) + level * 0.12)
        obstacles.append(MovingObstacle(x, y, direction, speed))

    return obstacles
