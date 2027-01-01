"""
按区域把 PC 设计坐标映射到移动端画面

移动端很多界面是 PC 界面整体放大约 1.25 倍，只是各组控件的锚点不同（底栏贴底、商店贴顶、详情贴右），
3D 场景（棋盘）则按镜头另有比例。逐个控件查表维护不过来，这里按「区域」配置线性变换：

    移动端坐标 = PC 坐标 × scale + offset

每个区域在 profile.yaml 的 remap.<名称> 里写成：

    - pc: [x1, y1, x2, y2]          # 区域覆盖的 PC 设计坐标范围
      scale: 1.25 | [sx, sy]        # 和 anchor 一起使用：以 anchor 为中心缩放（anchor 是 PC/移动端共同的不动点）
      anchor: [ax, ay]
      # 或者直接给出移动端范围 由两个矩形推出变换
      ios: [x1, y1, x2, y2]
      when:                         # 可选 原始画面（移动端坐标）里出现这些文字之一时区域才生效
        - {text: 收起, region: [1700, 940, 1880, 1030]}
      blank: true                   # 可选 移动端没有对应内容（例如 PC 多出的格子）：裁剪得到全黑图 点击不换算

没有区域覆盖的坐标原样使用（大部分居中的二维弹窗和 PC 一致）。
"""
from dataclasses import dataclass
from functools import lru_cache

from module.mobile import profile

W, H = 1920, 1080


@dataclass(frozen=True)
class Zone:
    name: str
    pc: tuple[float, float, float, float]
    sx: float
    sy: float
    bx: float
    by: float
    when: tuple = ()
    blank: bool = False

    @property
    def ios(self):
        x1, y1, x2, y2 = self.pc
        return (x1 * self.sx + self.bx, y1 * self.sy + self.by, x2 * self.sx + self.bx, y2 * self.sy + self.by)

    def forward(self, x, y):
        return x * self.sx + self.bx, y * self.sy + self.by

    def inverse(self, x, y):
        return (x - self.bx) / self.sx, (y - self.by) / self.sy

    def active(self, labels) -> bool:
        if not self.when:
            return True
        for rule in self.when:
            x1, y1, x2, y2 = rule["region"]
            texts = rule["text"] if isinstance(rule["text"], (list, tuple)) else (rule["text"],)
            for text, (x, y) in labels:
                if x1 <= x < x2 and y1 <= y < y2 and any(t in text for t in texts):
                    return True
        return False


def _zone(name: str, conf: dict) -> Zone:
    x1, y1, x2, y2 = (float(v) for v in conf["pc"])
    if "ios" in conf:
        i1, j1, i2, j2 = (float(v) for v in conf["ios"])
        sx, sy = (i2 - i1) / (x2 - x1), (j2 - j1) / (y2 - y1)
        bx, by = i1 - sx * x1, j1 - sy * y1
    else:
        scale = conf.get("scale", 1.0)
        sx, sy = (float(scale), float(scale)) if not isinstance(scale, (list, tuple)) else map(float, scale)
        ax, ay = (float(v) for v in conf.get("anchor", (0, 0)))
        bx, by = ax * (1 - sx), ay * (1 - sy)
    return Zone(name, (x1, y1, x2, y2), sx, sy, bx, by, tuple(conf.get("when", ())), bool(conf.get("blank", False)))


@lru_cache(maxsize=8)
def zones(name: str) -> tuple[Zone, ...]:
    return tuple(_zone(name, conf) for conf in profile().get("remap", {}).get(name, ()))


def _inside(rect, x, y, pad=0.0) -> bool:
    x1, y1, x2, y2 = rect
    return x1 - pad <= x < x2 + pad and y1 - pad <= y < y2 + pad


class Mapping:
    """一帧画面的区域映射：根据这一帧原始文字选出生效的区域"""

    def __init__(self, name: str, labels):
        """labels: [(文字, (x, y))]，坐标为移动端标准坐标"""
        self.zones = tuple(zone for zone in zones(name) if zone.active(labels))

    def zone_for_point(self, x, y) -> Zone | None:
        return next((zone for zone in self.zones if not zone.blank and _inside(zone.pc, x, y)), None)

    def zone_for_area(self, area) -> Zone | None:
        x1, y1, x2, y2 = area
        # 区域要基本落在同一个 zone 里（允许少量越界） 否则视为跨区域的大范围裁剪 原样使用
        for zone in self.zones:
            zx1, zy1, zx2, zy2 = zone.pc
            if x1 >= zx1 - 40 and y1 >= zy1 - 40 and x2 <= zx2 + 40 and y2 <= zy2 + 40:
                return zone
        return None

    def to_screen(self, point):
        x, y = point
        zone = self.zone_for_point(x, y)
        if zone is None:
            return x, y
        sx, sy = zone.forward(x, y)
        return round(min(max(sx, 0), W - 1)), round(min(max(sy, 0), H - 1))

    def screen_area(self, area):
        """PC 区域 → 移动端区域（整数像素，已限制在画面内）；落在 blank 区域时返回 None"""
        zone = self.zone_for_area(area)
        if zone is not None and zone.blank:
            return None
        x1, y1, x2, y2 = area
        if zone is not None:
            x1, y1 = zone.forward(x1, y1)
            x2, y2 = zone.forward(x2, y2)
        x1, x2 = (min(max(round(v), 0), W) for v in (x1, x2))
        y1, y2 = (min(max(round(v), 0), H) for v in (y1, y2))
        return x1, y1, x2, y2

    def to_design(self, point):
        """移动端坐标 → PC 设计坐标（用于 OCR 文字位置）"""
        x, y = point
        for zone in self.zones:
            if not zone.blank and _inside(zone.ios, x, y):
                px, py = zone.inverse(x, y)
                return round(px), round(py)
        return round(x), round(y)
