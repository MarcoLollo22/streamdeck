import time, os
import sys
os.environ["SDL_RENDER_DRIVER"] = sys.argv[1]
import pygame
from pygame._sdl2.video import Window, Renderer
pygame.init()
w = Window("Gioco di prova", size=(640, 480)); r = Renderer(w, accelerated=1, vsync=False)
t = time.time(); n = 0
while time.time() - t < 60:
    pygame.event.pump(); r.draw_color = (n % 255, 40, 90, 255); r.clear(); r.present(); n += 1; time.sleep(.01)
    if n % 200 == 0: print("gioco", n, round(time.time() - t, 2), flush=True)
