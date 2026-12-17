"""B33 回归测试：中文/emoji 字形渲染正确性（像素级）

背景：曾把 `ord(ch) >= 0x2190` 当作「是否 emoji」的判据，
而 CJK 汉字位于 U+4E00–U+9FFF，码位全部大于该阈值，
于是每个汉字都被交给无汉字字形的 Segoe UI Emoji 渲染 → 整屏中文变中空方框。

关键教训（务必保留此测试）：
    方框也有宽度，所以「渲染宽度变化」不能证明中文正确。
    必须看像素分布：方框中心无墨（中空），汉字中心有笔画。

本测试同时验证 emoji 仍走 emoji 字体（避免修 B33 时把 B18 改回去）。
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')

# 看门狗：字体渲染若异常挂起，不要拖死整轮回归
def _watchdog():
    time.sleep(120)
    sys.stderr.write('[watchdog] test_font_rendering 超时，强制退出\n')
    os._exit(2)


import threading
threading.Thread(target=_watchdog, daemon=True).start()

import pygame
pygame.init()
pygame.display.set_mode((10, 10))

from ui.font_manager import FontManager as F
import ui.hud as hud
import ui.menu as menu

PASS = 0
FAIL = 0
FAILURES = []


def check(label, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILURES.append(f'{label}  {detail}')
    print(f'  [{"OK " if cond else "FAIL"}] {label}' + (f'   {detail}' if detail else ''))


def center_ink(surf):
    """中心 40% 区域的不透明像素占比。

    中空方框 ≈ 0.000；真实汉字 ≈ 0.4~0.55。
    """
    w, h = surf.get_size()
    cx0, cx1 = int(w * 0.3), max(int(w * 0.3) + 1, int(w * 0.7))
    cy0, cy1 = int(h * 0.3), max(int(h * 0.3) + 1, int(h * 0.7))
    ink = total = 0
    for y in range(cy0, min(cy1, h)):
        for x in range(cx0, min(cx1, w)):
            total += 1
            if surf.get_at((x, y))[3] > 40:
                ink += 1
    return ink / max(1, total)


def ink_ratio(surf):
    """整体不透明像素占比。

    注意：display surface 无 alpha 通道，pixels_alpha 会抛
    「unsupported colormasks」，故统一用 get_at 逐像素读，兼容任意 surface。
    """
    w, h = surf.get_size()
    ink = 0
    for y in range(h):
        for x in range(w):
            if surf.get_at((x, y))[3] > 40:
                ink += 1
    return ink / max(1, w * h)


WHITE = (255, 255, 255)
CJK_MIN_INK = 0.15      # 汉字中心墨量下限（方框为 0）
EMOJI_MIN_INK = 0.02    # emoji 整体墨量下限

print('=== 1. 字符分类：汉字不得被判为符号（B33 根因）===')
CJK_CHARS = '弹球游戏积分商店设置帮助排行榜成就金币关卡模式开始继续退出'
for ch in CJK_CHARS:
    check(f'汉字「{ch}」U+{ord(ch):04X} 非符号', not F._is_symbol(ch))
check('has_symbol(纯中文) 为 False', F.has_symbol('开始游戏') is False)
check('has_symbol(数字英文) 为 False', F.has_symbol('v5.0 12345 ABC') is False)
check('has_symbol(空串) 为 False', F.has_symbol('') is False)

print()
print('=== 2. 字符分类：emoji/符号仍须走符号字体（守住 B18）===')
SYMBOL_CHARS = '🎮🏆💰🎯🛡🌈🧲💣⭐❤⚡✅❄★■●▲①→↑⏰'
for ch in SYMBOL_CHARS:
    check(f'符号「{ch}」U+{ord(ch):04X} 判为符号', F._is_symbol(ch))
check('has_symbol(中文+emoji) 为 True', F.has_symbol('🎮 弹球游戏') is True)

print()
print('=== 3. 像素级：单个汉字必须有笔画，不能是方框 ===')
# 单字才是可靠判据：多字文本的字间空隙会掩盖方框
for ch in '弹球游戏商店设置':
    base = center_ink(F.get(48).render(ch, True, WHITE))
    got = center_ink(F.render_mixed(ch, 48, WHITE))
    check(f'render_mixed「{ch}」中心墨 >= {CJK_MIN_INK}',
          got >= CJK_MIN_INK, f'中心墨={got:.3f}')
    check(f'render_mixed「{ch}」与中文字体基准一致',
          abs(got - base) < 0.02, f'{got:.3f} vs 基准 {base:.3f}')

print()
print('=== 4. 像素级：emoji 不得退化成中文字体的方框 ===')
if F.has_emoji_font():
    for ch in '🎮🏆💰🎯':
        emo = ink_ratio(F.get_emoji(32).render(ch, True, WHITE))
        mix = ink_ratio(F.render_mixed(ch, 32, WHITE))
        check(f'emoji「{ch}」有墨', mix >= EMOJI_MIN_INK, f'总墨={mix:.3f}')
        check(f'emoji「{ch}」与 emoji 字体一致', abs(mix - emo) < 0.02,
              f'{mix:.3f} vs {emo:.3f}')
else:
    print('  [SKIP] 本机无 emoji 字体，跳过 emoji 像素对比')

print()
print('=== 5. 像素级：真实菜单文本（含混排）===')
MENU_TEXTS = ['开始游戏', '继续游戏', '🎮 弹球游戏 v5.0', '💰 金币', '商店',
              '设置', '成就完成度', '🏆 最高关卡', '排行榜', '帮助', '退出游戏']
for t in MENU_TEXTS:
    got = center_ink(F.render_mixed(t, 24, WHITE))
    check(f'菜单文本「{t}」非中空', got >= CJK_MIN_INK, f'中心墨={got:.3f}')

print()
print('=== 6. UI 调用点已统一走 has_symbol（防同源缺陷复发）===')
# 用带 alpha 的离屏画布，避免 display surface 无 alpha 通道导致取样失真
for fn, name in ((hud._text, 'hud._text'), (menu._txt, 'ui.menu._txt')):
    # 纯中文：应走非混排分支，且像素与中文字体直渲一致
    plain = F.get(24).render('开始游戏', True, WHITE)
    canvas = pygame.Surface((plain.get_width() + 20, plain.get_height() + 20),
                            pygame.SRCALPHA)
    fn(canvas, '开始游戏', 24, WHITE, (10, 10))
    got = center_ink(canvas.subsurface((10, 10, *plain.get_size())))
    base = center_ink(plain)
    check(f'{name} 纯中文像素正确', abs(got - base) < 0.02,
          f'{got:.3f} vs {base:.3f}')
    # 混排：不得抛异常，且与 render_mixed 直渲像素一致
    mixref = F.render_mixed('🎮 弹球游戏', 24, WHITE)
    canvas2 = pygame.Surface((mixref.get_width() + 20, mixref.get_height() + 20),
                             pygame.SRCALPHA)
    try:
        fn(canvas2, '🎮 弹球游戏', 24, WHITE, (10, 10))
        got2 = ink_ratio(canvas2.subsurface((10, 10, *mixref.get_size())))
        ok = abs(got2 - ink_ratio(mixref)) < 0.02
        detail = f'{got2:.3f} vs {ink_ratio(mixref):.3f}'
    except Exception as exc:
        ok, detail = False, f'异常: {exc}'
    check(f'{name} 混排渲染像素正确', ok, detail)

# 源码层面确认两处不再自行用阈值判定
for rel in ('ui/hud.py', 'ui/menu.py'):
    with open(os.path.join(ROOT, rel), encoding='utf-8') as fh:
        src = fh.read()
    check(f'{rel} 无旧阈值判定', 'SYMBOL_THRESHOLD' not in src)
    check(f'{rel} 使用 has_symbol', 'FontManager.has_symbol(' in src)

print()
print('=== 7. 字体缓存仍生效（守住 P01-P03 性能修复）===')
before = F.stats()
for _ in range(200):
    F.render_mixed('🎮 弹球游戏 v5.0', 24, WHITE)
after = F.stats()
check('200 次渲染后缓存条目未增长', after == before, f'{before} -> {after}')

print()
print(f'=== 汇总：通过 {PASS} / 失败 {FAIL} ===')
if FAILURES:
    print('失败明细：')
    for f in FAILURES:
        print('  -', f)
pygame.quit()
sys.exit(1 if FAIL else 0)
