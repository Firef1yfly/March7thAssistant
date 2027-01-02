"""货币战争的移动端（iOS / PlayCover）画面适配

上游的识别全部基于 1920×1080 PC 设计坐标（文字位置、像素裁剪、点击点）。移动端画面按 assets/mobile/profile.yaml
的 remap.currency_wars 区域换算：OCR 文字位置换回 PC 坐标，裁剪时取移动端对应区域再缩放到 PC 尺寸，点击和拖动换到移动端坐标。
业务逻辑不感知移动端。
"""
import re
from functools import cached_property

import cv2
import numpy as np

from module.mobile.remap import Mapping
from tasks.weekly import currency_wars_ui as ui

PROFILE = "currency_wars"
HOME_MIN_BRIGHTNESS = 30  # 首页正常约 74；结束对局后转场时淡出的首页约 10


class MobileFrame(ui.Frame):
    mapping: Mapping

    @classmethod
    def from_ocr(cls, image, results):
        sx, sy = 1920 / image.width, 1080 / image.height
        raw = []
        for box, (value, confidence) in results:
            if box is None or not len(box) or confidence < 0.52:
                continue
            x = sum(p[0] for p in box) * sx / len(box)
            y = sum(p[1] for p in box) * sy / len(box)
            raw.append((ui.normalized(value), (x, y), confidence))
        mapping = Mapping(PROFILE, [(text, point) for text, point, _ in raw])
        frame = cls(image, tuple(ui.Label(text, mapping.to_design(point), confidence)
                                 for text, point, confidence in raw))
        frame.mapping = mapping
        return frame

    @cached_property
    def page(self):
        page = super().page
        # 结束对局后先闪过一帧淡出中的首页，随后才是结算页，不能当作已回到首页
        if page == ui.Page.HOME and self.pixels.mean() < HOME_MIN_BRIGHTNESS:
            return ui.Page.UNKNOWN
        if page == ui.Page.UNKNOWN and self._looks_like_prep_board():
            return ui.Page.BOARD
        return page

    def _looks_like_prep_board(self):
        """棋盘 remap 未激活或局部 OCR 漏读时，用备战顶栏、出战按钮和已有棋盘字段兜底。"""
        if not self.stage or not self.find("备战阶段", area=ui.BOARD_STAGE):
            return False
        if self.shop_open or self.combat_buttons or self.preparation_banner:
            return False
        if self.board_advance is None:
            return False
        front = self.find("前台区域", contains=True)
        back = self.find("后台区域", contains=True)
        if front is not None and back is not None:
            return 250 <= front.point[1] <= 430 and 520 <= back.point[1] <= 700 and front.point[1] < back.point[1]
        return bool(self._board_rows_visible() or self.capacity is not None or self.field_slots())

    def claim_available(self):
        available = super().claim_available()
        score = self.ratio(ui.WEEKLY_SCORE)
        if available is not None or score is None:
            return available
        # 移动端一屏只有 8 个档位（PC 全部可见），看不到最后的满分档；已达到的档位全部可见时逐个核对即可
        tiers = sorted((label.point[0], int(label.text)) for label in self.texts((72, 562, 1834, 624))
                       if re.fullmatch(r"\d{1,7}", label.text))
        if len(tiers) < 6 or tiers[0][0] > 230 or tiers[-1][0] < 1600:
            return None
        gaps = np.diff([x for x, _ in tiers])
        if gaps.max() > 1.45 * np.median(gaps) or any(a[1] >= b[1] for a, b in zip(tiers, tiers[1:])):
            return None
        reached = [x for x, threshold in tiers if threshold <= score[0]]
        if len(reached) == len(tiers) and score[0] != score[1]:
            return None
        return False if all(self._tier_claimed(x) for x in reached) else None

    def _tier_claimed(self, x):
        # 档位的「已领取」对勾比 PC 大 1.25 倍，中心在 y=509
        tile = cv2.resize(self.pixels[464:554, x - 50:x + 50], (80, 72), interpolation=cv2.INTER_AREA)
        mark = ui.template("screen/currency_wars/s2_points_claimed.png")
        return cv2.matchTemplate(tile, mark, cv2.TM_CCOEFF_NORMED).max() >= 0.85

    def crop(self, area):
        x1, y1, x2, y2 = area
        width, height = x2 - x1, y2 - y1
        screen = self.mapping.screen_area(area)
        if width <= 0 or height <= 0:
            return self.pixels[y1:y2, x1:x2]
        if screen is None:
            # 移动端没有对应内容（例如 PC 多出的装备格） 按空白处理
            return np.zeros((height, width, 3), dtype=self.pixels.dtype)
        sx1, sy1, sx2, sy2 = screen
        part = self.pixels[sy1:sy2, sx1:sx2]
        if part.size == 0:
            return self.pixels[y1:y2, x1:x2]
        if part.shape[1] == width and part.shape[0] == height:
            return part
        interpolation = cv2.INTER_AREA if part.shape[1] > width else cv2.INTER_LINEAR
        return cv2.resize(part, (width, height), interpolation=interpolation)

    def to_screen(self, point):
        return self.mapping.to_screen(point)


def frame_from_ocr(image, results):
    return MobileFrame.from_ocr(image, results)


def to_screen(frame, point):
    """点击/拖动坐标换到移动端；PC 帧原样返回"""
    return frame.to_screen(point) if isinstance(frame, MobileFrame) else point
