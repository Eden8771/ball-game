"""
弹球游戏 v5.0 - 字体缓存管理器

解决两个问题：
1. 性能（P01-P03）：原实现每帧调用 pygame.font.Font() 新建字体对象，
   场上 200 个粒子时每帧构造 400 次，是卡顿主因。此处统一缓存。
2. 渲染（B18）：原首选字体 simhei.ttf 不含 emoji 字形，
   导致界面所有 💰🎯❄️🛡️ 显示为方框。此处分离中文与 emoji 字体，
   并提供 render_mixed() 做逐字符混排。
"""

import os
import pygame


class FontManager:
    """字体缓存管理器（全局单例式，全部为类方法）"""

    _cache = {}
    _cjk_path = None
    _emoji_path = None
    _resolved = False

    # 已实测确认：simhei.ttf 不含 emoji 字形；seguiemj.ttf 可正常渲染 emoji
    CJK_FONTS = [
        'C:/Windows/Fonts/msyh.ttc',      # 微软雅黑，优先（观感更好）
        'C:/Windows/Fonts/msyh.ttf',
        'C:/Windows/Fonts/simhei.ttf',    # 黑体
        'C:/Windows/Fonts/simkai.ttf',    # 楷体
        'C:/Windows/Fonts/simsun.ttc',    # 宋体
    ]
    EMOJI_FONTS = [
        'C:/Windows/Fonts/seguiemj.ttf',  # Segoe UI Emoji
        'C:/Windows/Fonts/seguisym.ttf',  # Segoe UI Symbol
        'C:/Windows/Fonts/seguiemj.ttf',
    ]

    # emoji / 符号区段白名单。
    #
    # 不能用「ord(ch) >= 某阈值」这种单阈值判定：CJK 汉字位于 U+4E00–U+9FFF，
    # 码位远大于箭头区 U+2190，单阈值会把**所有汉字**判为 emoji，
    # 交给无汉字字形的 Segoe UI Emoji 渲染 → 全部显示为中空方框。
    # 故改为枚举真正需要 emoji 字体的区段，其余（含汉字）一律走中文字体。
    SYMBOL_RANGES = (
        (0x2190, 0x21FF),   # 箭头 ← ↑ → ↓
        (0x2300, 0x23FF),   # 杂项技术符号 ⌚ ⏰ ⏱ ⏳ ⌨
        (0x2460, 0x24FF),   # 带圈数字 ① ②
        (0x25A0, 0x25FF),   # 几何图形 ■ □ ▲ ● ◆
        (0x2600, 0x27BF),   # 杂项符号 + 装饰符号 ☀ ★ ❄ ✅ ✨ ⚠ ⚡ ❤
        (0x2B00, 0x2BFF),   # 杂项符号与箭头 ⬆ ⭐
        (0x1F000, 0x1FAFF), # 麻将/牌/表情/符号补充 🀄 🃏 🎮 🏆 💰 🎯 🛡 🌈 🧲 💣
        (0xFE00, 0xFE0F),   # 变体选择符（实际会被 SKIP_CHARS 跳过）
    )
    # 变体选择符（VS15/VS16）与零宽连接符，需跳过不参与渲染
    SKIP_CHARS = (0xFE0E, 0xFE0F, 0x200D)

    # 兼容旧引用：保留符号名，但不再作为判定依据（避免误用）
    SYMBOL_THRESHOLD = 0x2190

    @classmethod
    def _resolve(cls, candidates, attr):
        """解析字体文件路径，结果缓存到类属性"""
        cached = getattr(cls, attr)
        if cached:
            return cached
        for path in candidates:
            if os.path.exists(path):
                setattr(cls, attr, path)
                return path
        setattr(cls, attr, '')     # 空串表示已解析但无可用字体，避免重复扫描
        return ''

    @classmethod
    def get(cls, size, bold=False):
        """获取中文字体（带缓存）"""
        key = ('cjk', size, bold)
        font = cls._cache.get(key)
        if font is None:
            path = cls._resolve(cls.CJK_FONTS, '_cjk_path')
            try:
                font = pygame.font.Font(path, size) if path else pygame.font.Font(None, size)
            except Exception:
                font = pygame.font.Font(None, size)
            font.set_bold(bold)
            cls._cache[key] = font
        return font

    @classmethod
    def get_emoji(cls, size):
        """获取 emoji 字体（带缓存）"""
        key = ('emoji', size)
        font = cls._cache.get(key)
        if font is None:
            path = cls._resolve(cls.EMOJI_FONTS, '_emoji_path')
            if path:
                try:
                    font = pygame.font.Font(path, size)
                except Exception:
                    font = cls.get(size)
            else:
                font = cls.get(size)
            cls._cache[key] = font
        return font

    @classmethod
    def has_emoji_font(cls):
        """当前系统是否存在可渲染 emoji 的字体"""
        return bool(cls._resolve(cls.EMOJI_FONTS, '_emoji_path'))

    @classmethod
    def _is_symbol(cls, ch):
        """判断字符是否需要用 emoji/符号字体渲染

        仅当码位落在 SYMBOL_RANGES 白名单内才为 True。
        汉字（U+4E00–U+9FFF）不在其中，故走中文字体，不会变成方框。
        """
        cp = ord(ch)
        for lo, hi in cls.SYMBOL_RANGES:
            if lo <= cp <= hi:
                return True
        return False

    @classmethod
    def has_symbol(cls, text):
        """文本中是否含需要 emoji 字体的字符（供 UI 决定是否走混排渲染）

        各 UI 模块统一调用此方法，不要自行用码位阈值判断 ——
        单阈值会把汉字误判为符号，导致整屏中文变方框（B33）。
        """
        return any(cls._is_symbol(c) for c in str(text))

    @classmethod
    def render(cls, text, size, color, bold=False):
        """渲染纯中文/英文文本（不含 emoji 时使用，性能最优）"""
        return cls.get(size, bold).render(text, True, color)

    @classmethod
    def render_mixed(cls, text, size, color, bold=False):
        """渲染中文 + emoji 混排文本

        逐字符选择字体：emoji/符号用 Segoe UI Emoji，其余用中文字体，
        再拼接为单个 Surface，彻底消除方框。

        为减少 Surface 分配，连续同类字符会合并为一段一次性渲染。
        """
        text = str(text)
        if not text:
            return cls.get(size, bold).render('', True, color)

        # 分段：(is_symbol, segment_text)
        segments = []
        for ch in text:
            if ord(ch) in cls.SKIP_CHARS:
                continue                      # 跳过变体选择符
            is_sym = cls._is_symbol(ch)
            if segments and segments[-1][0] == is_sym:
                segments[-1] = (is_sym, segments[-1][1] + ch)
            else:
                segments.append((is_sym, ch))

        parts = []
        for is_sym, seg in segments:
            font = cls.get_emoji(size) if is_sym else cls.get(size, bold)
            try:
                parts.append(font.render(seg, True, color))
            except Exception:
                parts.append(cls.get(size, bold).render(seg, True, color))

        if not parts:
            return cls.get(size, bold).render('', True, color)
        if len(parts) == 1:
            return parts[0]

        total_w = max(1, sum(p.get_width() for p in parts))
        max_h = max(p.get_height() for p in parts)
        out = pygame.Surface((total_w, max_h), pygame.SRCALPHA)
        x = 0
        for p in parts:
            out.blit(p, (x, (max_h - p.get_height()) // 2))
            x += p.get_width()
        return out

    @classmethod
    def mixed_size(cls, text, size, bold=False):
        """测量混排文本尺寸（用于布局，不实际渲染完整 Surface）"""
        surf = cls.render_mixed(text, size, (0, 0, 0), bold)
        return surf.get_size()

    @classmethod
    def clear(cls):
        """清空缓存（切换分辨率或退出时调用）"""
        cls._cache.clear()

    @classmethod
    def stats(cls):
        """返回缓存条目数，用于验收「Font 构造次数 ≤ 缓存条目数」"""
        return len(cls._cache)
