"""Simple Rockets 2 — Pixel Edition 入口：窗口、缩放、主循环与场景切换。"""

import os
import sys

import pygame

from .config import P, TARGET_FPS, VH, VW
from .scenes import FlightScene, MenuScene, VABScene


class App:
    def __init__(self, window=(1280, 720), headless=False, fullscreen=None):
        pygame.init()
        pygame.display.set_caption("简单火箭 2 · 像素版")
        self.headless = headless
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        self.window = window
        # 默认全屏（平板友好）；--windowed 可退回窗口模式
        self.fullscreen = (not headless) if fullscreen is None else fullscreen
        flags = pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE
        size = (0, 0) if self.fullscreen else window
        self.screen = pygame.display.set_mode(size, flags)
        self.touch = False       # 检测到手指事件后置真
        self.hit_pad = 0         # 触控时按钮热区放大像素
        self._fingers = set()    # 当前按下的手指
        self._finger_anchor = None
        self.surface = pygame.Surface((VW, VH)).convert()
        self.clock = pygame.time.Clock()
        self.running = True
        self.mouse = (0, 0)
        self.scale = 1
        self.offset = (0, 0)
        self._recalc()
        self.last_craft = None
        self.scene = MenuScene(self)
        self.scene_name = "menu"
        self._shot_idx = 0

    # ------------------------------------------------------------ 缩放
    def _recalc(self):
        ww, wh = self.screen.get_size()
        self.scale = max(1, min(ww // VW, wh // VH))
        self.offset = ((ww - VW * self.scale) // 2, (wh - VH * self.scale) // 2)

    def _virtual_pos(self, pos):
        ox, oy = self.offset
        return (int((pos[0] - ox) // self.scale), int((pos[1] - oy) // self.scale))

    def mouse_in(self, rect):
        p = self.hit_pad
        x, y, w, h = rect
        return (x - p) <= self.mouse[0] < (x + w + p) and (y - p) <= self.mouse[1] < (y + h + p)

    # ------------------------------------------------------------ 场景
    def to_menu(self):
        self.scene = MenuScene(self)
        self.scene_name = "menu"

    def to_vab(self, craft=None):
        self.scene = VABScene(self, craft)
        self.scene_name = "vab"

    def launch(self, craft):
        self.last_craft = craft
        self.scene = FlightScene(self, craft)
        self.scene_name = "flight"

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(self.window, pygame.RESIZABLE)
        self._recalc()

    # ------------------------------------------------------------ 触控
    def _touch_on(self):
        if not self.touch:
            self.touch = True
            self.hit_pad = 5

    def _finger_events(self, e):
        """把 FINGER* 事件翻译成鼠标事件，单指点击/拖动，双指暂停。"""
        self._touch_on()
        ww, wh = self.screen.get_size()
        pos = self._virtual_pos((int(e.x * ww), int(e.y * wh)))
        if e.type == pygame.FINGERDOWN:
            self._fingers.add(e.finger_id)
            if len(self._fingers) > 1:
                # 第二根手指：等价于 ESC（暂停 / 退回）
                yield pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE,
                                         mod=0, unicode="")
                return
            self._finger_anchor = pos
            self.mouse = pos
            yield pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=(0, 0),
                                     buttons=(1, 0, 0))
            yield pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1)
        elif e.type == pygame.FINGERMOTION:
            if e.finger_id not in self._fingers or len(self._fingers) > 1:
                return
            rel = (pos[0] - self.mouse[0], pos[1] - self.mouse[1])
            self.mouse = pos
            yield pygame.event.Event(pygame.MOUSEMOTION, pos=pos, rel=rel,
                                     buttons=(1, 0, 0))
        elif e.type == pygame.FINGERUP:
            self._fingers.discard(e.finger_id)
            if self._fingers:
                return
            if self._finger_anchor is None:
                return
            self._finger_anchor = None
            self.mouse = pos
            yield pygame.event.Event(pygame.MOUSEBUTTONUP, pos=pos, button=1)

    def quit(self):
        self.running = False

    # ------------------------------------------------------------ 截图
    def screenshot(self):
        os.makedirs("screenshots", exist_ok=True)
        path = os.path.join("screenshots", f"sr2_pixel_{self._shot_idx:02d}.png")
        self._shot_idx += 1
        pygame.image.save(pygame.transform.scale(self.surface, (VW * 3, VH * 3)), path)
        return path

    # ------------------------------------------------------------ 主循环
    def step(self, dt):
        if not self._fingers and not self.touch:
            self.mouse = self._virtual_pos(pygame.mouse.get_pos())
        self.scene.update(dt)
        self.scene.draw(self.surface)

    def draw_scaled(self):
        ww, wh = self.screen.get_size()
        self.screen.fill(P["void"])
        scaled = pygame.transform.scale(self.surface, (VW * self.scale, VH * self.scale))
        self.screen.blit(scaled, self.offset)
        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(TARGET_FPS) / 1000.0)
            if not self._fingers and not self.touch:
                self.mouse = self._virtual_pos(pygame.mouse.get_pos())
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                    continue
                if e.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
                    for ne in self._finger_events(e):
                        self.scene.handle_event(ne)
                    continue
                # SDL 会把触摸合成成鼠标事件，这里丢弃，避免一次点击触发两次
                if e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                              pygame.MOUSEMOTION) and getattr(e, "touch", False):
                    continue
                if e.type == pygame.VIDEORESIZE and not self.fullscreen:
                    self.screen = pygame.display.set_mode((e.w, e.h), pygame.RESIZABLE)
                    self._recalc()
                    continue
                if e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                    e.pos = self._virtual_pos(e.pos)
                elif e.type == pygame.MOUSEMOTION:
                    e.pos = self._virtual_pos(e.pos)
                if e.type == pygame.KEYDOWN and e.key == pygame.K_F12:
                    self.screenshot()
                    continue
                self.scene.handle_event(e)
            self.step(dt)
            self.draw_scaled()
        pygame.quit()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    window = (1280, 720)
    fullscreen = None
    for arg in argv:
        if arg in ("--windowed", "-w"):
            fullscreen = False
        elif arg in ("--fullscreen", "-f"):
            fullscreen = True
        elif arg.startswith("--size="):
            try:
                w, h = arg.split("=", 1)[1].lower().split("x")
                window = (int(w), int(h))
            except ValueError:
                pass
    app = App(window=window, fullscreen=fullscreen)
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
