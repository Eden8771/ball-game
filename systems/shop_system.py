"""
弹球游戏 v4.0 - 商店系统模块
管理金币和永久升级购买
"""


class ShopSystem:
    """商店系统 - 管理虚拟货币和永久升级"""
    
    def __init__(self, save_system):
        self.save_system = save_system
        
        # 从存档加载金币数量
        self.coins = save_system.get_coins()
        
        # 定义可购买项目
        self.shop_items = {
            'extra_initial_score': {
                'name': '初始积分+200',
                'price': 500,
                'description': '每局开始多200积分',
                'purchased': False,
                'effect': {'type': 'initial_score_bonus', 'value': 200}
            },
            'extra_free_ball': {
                'name': '免费球+1',
                'price': 800,
                'description': '初始免费球增加到6个',
                'purchased': False,
                'effect': {'type': 'free_ball_bonus', 'value': 1}
            },
            'penalty_reduction': {
                'name': '扣分减免10%',
                'price': 1000,
                'description': '每秒扣分减少10%',
                'purchased': False,
                'effect': {'type': 'penalty_reduction', 'value': 0.1}
            },
            'ball_price_discount': {
                'name': '球价格折扣',
                'price': 1500,
                'description': '付费球价格降低20%',
                'purchased': False,
                'effect': {'type': 'ball_price_discount', 'value': 0.2}
            },
            'unlock_all_themes': {
                'name': '解锁全部主题',
                'price': 2000,
                'description': '立即解锁所有背景主题',
                'purchased': False,
                'effect': {'type': 'unlock_themes', 'value': True}
            }
        }
        
        # 从存档加载已购买状态
        saved_purchases = save_system.get_shop_purchases()
        for item_id, purchased in saved_purchases.items():
            if item_id in self.shop_items and purchased:
                self.shop_items[item_id]['purchased'] = True
    
    def get_coins(self):
        """获取当前金币数量"""
        return self.coins
    
    def add_coins(self, amount):
        """添加金币（游戏结束后调用）

        v5.0 修复（B28）：原实现只调 set_coins() 修改内存中的 data，
        而 set_coins() 本身不落盘 —— 若进程在此之前结束，金币会丢失。
        """
        amount = max(0, int(amount))
        self.coins += amount
        self.save_system.set_coins(self.coins)
        self.save_system.flush()
        return amount

    def purchase_item(self, item_id):
        """购买商品

        Returns:
            tuple: (success: bool, message: str)
        """
        if item_id not in self.shop_items:
            return False, "商品不存在"

        item = self.shop_items[item_id]

        # 检查是否已购买
        if item['purchased']:
            return False, "该商品已购买"

        # 检查金币是否足够
        if self.coins < item['price']:
            return False, f"金币不足（需要{item['price']}，当前{self.coins}）"

        # 执行购买
        self.coins -= item['price']
        item['purchased'] = True

        # 保存到存档
        # v5.0 修复（B28）：set_coins() 与 purchase_shop_item() 都只修改
        # 内存中的 data，均不落盘。原实现缺少 flush()，导致「金币已扣、
        # 购买标记已置位，但退出游戏后购买记录消失」——玩家花掉的金币
        # 买不到任何永久效果。现显式落盘。
        self.save_system.set_coins(self.coins)
        self.save_system.purchase_shop_item(item_id)
        if not self.save_system.flush():
            # 落盘失败必须回滚，否则内存与磁盘状态不一致
            self.coins += item['price']
            item['purchased'] = False
            self.save_system.set_coins(self.coins)
            return False, "保存失败，购买已取消（金币未扣除）"

        return True, f"成功购买：{item['name']}"
    
    def get_active_upgrades(self):
        """获取当前生效的升级效果"""
        upgrades = {}
        for item_id, item in self.shop_items.items():
            if item['purchased']:
                effect = item['effect']
                upgrades[effect['type']] = effect['value']
        return upgrades
    
    def get_shop_items_list(self):
        """获取商品列表（用于UI显示）"""
        return self.shop_items
    
    def reset_for_testing(self):
        """重置商店状态（仅用于测试）"""
        self.coins = 0
        for item in self.shop_items.values():
            item['purchased'] = False
        self.save_system.set_coins(0)
        self.save_system.reset_shop_purchases()
