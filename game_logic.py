"""
弹球游戏 v3.2 - 游戏逻辑模块
包含碰撞检测、障碍物生成等核心游戏逻辑函数
"""

import math
import random
from constants import *


def check_ball_collision(ball1, ball2):
    """检测两个球之间的碰撞并处理反弹，返回是否发生碰撞"""
    dx = ball2.x - ball1.x
    dy = ball2.y - ball1.y
    distance = math.sqrt(dx ** 2 + dy ** 2)
    
    # 如果两球距离小于半径之和，说明发生碰撞
    if distance < ball1.radius + ball2.radius:
        # 计算碰撞后的新速度（弹性碰撞）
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
        
        # 交换法线方向的速度（假设质量相等）
        v1n_new = v2n
        v2n_new = v1n
        
        # 重新组合速度
        ball1.dx = v1n_new * nx + v1t * tx
        ball1.dy = v1n_new * ny + v1t * ty
        ball2.dx = v2n_new * nx + v2t * tx
        ball2.dy = v2n_new * ny + v2t * ty
        
        # 分离重叠的球
        overlap = (ball1.radius + ball2.radius - distance) / 2
        ball1.x -= overlap * nx
        ball1.y -= overlap * ny
        ball2.x += overlap * nx
        ball2.y += overlap * ny
        
        return True
    
    return False


def generate_obstacles(level):
    """根据关卡生成障碍物
    
    Args:
        level: 当前关卡数
        
    Returns:
        obstacles: 障碍物列表
    """
    from systems.obstacle_system import MovingObstacle
    
    obstacles = []
    if level >= 2:
        # 第2关开始有移动挡板
        obstacle_count = min(2, (level - 1) // 2)
        for _ in range(obstacle_count):
            direction = random.choice(['horizontal', 'vertical'])
            x = random.randint(100, WINDOW_WIDTH - 150)
            y = random.randint(100, WINDOW_HEIGHT - 150)
            speed = random.uniform(2, 4)
            obstacles.append(MovingObstacle(x, y, direction, speed))
    
    return obstacles
