"""字体渲染正确性诊断：像素级验证中文是否被渲染成方框。

关键教训：方框也有宽度，所以「渲染宽度变化」不能证明中文正确。
必须检查像素分布：方框是中空矩形（中心无墨），汉字是笔画（中心有墨）。
"""
import os
import sys

sys.path.insert(0, r'D:\Workspace\Non-sandboxed\ball-game')
os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import pygame
pygame.init()
pygame.display.set_mode((10, 10))

from ui.font_manager import FontManager as F


def ink_stats(surf):
    """统计不透明像素占比与中心区域墨量"""
    w, h = surf.get_size()
    total = 0
    ink = 0
    center_ink = 0
    # 中心 40% 区域
    cx0, cx1 = int(w * 0.3), int(w * 0.7)
    cy0, cy1 = int(h * 0.3), int(h * 0.7)
    center_total = 0
    for y in range(h):
        for x in range(w):
            a = surf.get_at((x, y))[3]
            total += 1
            if a > 40:
                ink += 1
                if cx0 <= x < cx1 and cy0 <= y < cy1:
                    center_ink += 1
            if cx0 <= x < cx1 and cy0 <= y < cy1:
                center_total += 1
    return {
        'size': (w, h),
        'ink_ratio': ink / max(1, total),
        'center_ink_ratio': center_ink / max(1, center_total),
    }


def describe(name, surf):
    s = ink_stats(surf)
    print(f'  {name:<28} size={s["size"]}  总墨={s["ink_ratio"]:.3f}  '
          f'中心墨={s["center_ink_ratio"]:.3f}')
    return s


print('=== 字体路径解析 ===')
print('  CJK   :', F._resolve(F.CJK_FONTS, '_cjk_path'))
print('  EMOJI :', F._resolve(F.EMOJI_FONTS, '_emoji_path'))

print()
print('=== 字符分类（当前实现）===')
for ch in '弹球游戏积分商店设置帮助':
    print(f'  {ch} U+{ord(ch):04X} -> is_symbol={F._is_symbol(ch)}')

print()
print('=== 像素对比：中文字体 vs emoji 字体 vs render_mixed ===')
# 直接用中文字体渲染「弹」——应为正确字形
cjk_surf = F.get(48).render('弹', True, (255, 255, 255))
a = describe('中文字体渲染「弹」', cjk_surf)

# 用 emoji 字体渲染「弹」——预期方框
emo_surf = F.get_emoji(48).render('弹', True, (255, 255, 255))
b = describe('emoji字体渲染「弹」', emo_surf)

# render_mixed 实际走的分支
mixed = F.render_mixed('弹', 48, (255, 255, 255))
c = describe('render_mixed「弹」', mixed)

print()
print('=== 判定 ===')
# 方框特征：中心几乎无墨（中空）
box_like = c['center_ink_ratio'] < 0.05
correct = c['center_ink_ratio'] > 0.15
print(f'  render_mixed 中心墨量 = {c["center_ink_ratio"]:.3f}')
print(f'  中文字体基准中心墨量 = {a["center_ink_ratio"]:.3f}')
if box_like:
    print('  >>> 结论：render_mixed 输出中空方框（BUG 确认）')
elif correct:
    print('  >>> 结论：render_mixed 输出正确汉字字形')
else:
    print('  >>> 结论：介于两者之间，需进一步核查')

print()
print('=== 典型菜单文本 ===')
for t in ['开始游戏', '🎮 弹球游戏 v5.0', '💰 金币', '商店', '设置',
          '成就完成度', '🏆 最高关卡', '排行榜']:
    s = F.render_mixed(t, 24, (255, 255, 255))
    st = ink_stats(s)
    has_cjk = any('\u4e00' <= ch <= '\u9fff' for ch in t)
    flag = '中空(方框)' if st['center_ink_ratio'] < 0.05 else '有笔画'
    print(f'  {t:<22} 中心墨={st["center_ink_ratio"]:.3f} {flag}')
