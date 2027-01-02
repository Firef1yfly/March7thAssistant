"""货币战争 Android pc_1080 画面换算：文字位置取自实机截图"""
import numpy as np
import pytest
from PIL import Image

from tasks.weekly import currency_wars_ui as ui
from tasks.weekly.currency_wars_mobile import MobileFrame


def frame(*labels, brightness=230):
    image = Image.fromarray(np.full((1080, 1920, 3), brightness, dtype=np.uint8))
    return MobileFrame.from_ocr(image, [
        ([(x - 5, y - 5), (x + 5, y - 5), (x + 5, y + 5), (x - 5, y + 5)], (text, 0.99)) for text, x, y in labels
    ])


def test_saved_match_end_button():
    f = frame(("入画奇航", 192, 72), ("标准博弈", 838, 168), ("进行中", 154, 213), ("标准博弈", 192, 294),
              ("当前进度2-1", 1531, 844), ("结束并结算", 1266, 958), ("继续进度", 1636, 958))
    assert f.page == ui.Page.MODES and f.unfinished_match
    assert f.to_screen(f.end_match_button().point) == (1266, 958)
    assert f.to_screen(f.find("继续进度", area=ui.BOTTOM_RIGHT).point) == (1636, 958)


def test_end_match_confirm_dialog():
    f = frame(("提示", 734, 292), ("选择放弃并结算将直接结算并重置进度。", 957, 379),
              ("确定结束进程吗？", 810, 418), ("放弃并结算", 984, 794))
    assert f.page == ui.Page.END_MATCH_CONFIRM
    x, y = f.to_screen(f.end_match_confirm().point)
    assert abs(x - 984) <= 1 and abs(y - 794) <= 1


@pytest.mark.parametrize("brightness, page", [(74, ui.Page.HOME), (10, ui.Page.UNKNOWN)])
def test_fading_home_is_not_home(brightness, page):
    f = frame(("入画奇航", 180, 150), ("开始「货币战争」", 1520, 974), brightness=brightness)
    assert f.page == page


def test_mobile_frame_maps_crop_and_point():
    f = frame(("备战阶段", 520, 30), ("前台区域", 960, 300))
    assert f.to_screen((960, 300)) == (960, 286)
    assert f.crop((330, 180, 1645, 800)).shape[:2] == (620, 1315)


def test_mobile_frame_blank_zone():
    f = frame(("购买经验", 130, 835), ("商店", 1780, 980))
    blank = f.crop((1645, 520, 1920, 720))
    assert blank.size == 0 or blank.max() == 0


def test_unmapped_prep_board_falls_back_to_board_page():
    f = frame(
        ("备战阶段", 516, 32), ("1-1", 516, 71), ("前台区域", 966, 360),
        ("后台区域", 966, 607), ("出战", 1792, 722), ("商店", 1623, 981),
        ("购买经验", 297, 862),
    )
    assert f.page == ui.Page.BOARD
    assert f.stage == "1-1"
    assert f.board_advance.text == "出战"


def test_homepage_and_offset_front_only_are_not_prep_board():
    home = frame(("入画奇航", 180, 150), ("开始「货币战争」", 1520, 974))
    assert home.page == ui.Page.HOME
    incomplete = frame(
        ("备战阶段", 516, 32), ("1-1", 516, 71), ("前台区域", 966, 360),
        ("商店", 1623, 981), ("出战", 1792, 722),
    )
    assert incomplete.page == ui.Page.UNKNOWN


def test_prep_board_fallback_without_shop_label():
    """run6-56 真机帧：商店被 OCR 漏读，但备战顶栏/出战/卡位都正常，仍判 BOARD。"""
    f = frame(
        ("备战阶段", 515, 30), ("1-1", 514, 69), ("前台区域", 972, 302),
        ("后台区域", 973, 576), ("出战", 1792, 721), ("出售", 120, 834),
        ("购买经验", 132, 835),
    )
    assert f.page == ui.Page.BOARD
    assert f.board_advance.text == "出战"
