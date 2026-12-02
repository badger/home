import os
import random

os.chdir("/system/apps/carrot_catch")
rabbit = image.load("assets/rabbit.png")
carrot = image.load("assets/carrot.png")
bug = image.load("assets/bug.png")
ink = color.rgb(45, 28, 47)
soil = color.rgb(78, 51, 74)
seed = color.rgb(105, 76, 97)
cream = color.rgb(255, 242, 225)
mint = color.rgb(158, 230, 191)
orange = color.rgb(255, 87, 10)
screen.font = font.nope
w, h = screen.width, screen.height
floor = h - 8
mode = "title"
x = w / 2
score = 0
lives = 3
drops = []
spawn = 0
flash = 0
neutral = 0


def lean():
    ax = badge.imu()[0]
    return -ax if badge.upside_down() else ax


def start():
    global mode, x, score, lives, spawn, flash, neutral
    mode, x, score, lives = "play", w / 2, 0, 3
    spawn, flash, neutral = 0, 0, lean()
    drops.clear()


def advance(dt):
    global mode, x, score, lives, spawn, flash
    direction = (lean() - neutral) / 6500
    if abs(direction) < 0.1:
        direction = 0
    if badge.held(BUTTON_LEFT) or badge.held(BUTTON_RIGHT):
        direction = int(badge.held(BUTTON_RIGHT)) - int(badge.held(BUTTON_LEFT))
    x = max(9, min(w - 9, x + max(-1, min(1, direction)) * 116 * dt))
    spawn -= dt
    flash = max(0, flash - dt)
    if spawn <= 0:
        drops.append([random.randrange(5, w - 5), 14, random.randrange(4) == 0])
        spawn = max(0.45, 0.95 - score * 0.018)
    for i in range(len(drops) - 1, -1, -1):
        item = drops[i]
        item[1] += (38 + min(score, 24) * 1.5) * dt
        if floor - 18 <= item[1] + 4 and item[1] - 4 < floor and abs(item[0] - x) <= 10:
            drops.pop(i)
            if item[2]:
                lives -= 1
                flash = 0.35
                if lives == 0:
                    mode = "over"
                    break
            else:
                score += 1
                flash = 0.2
        elif item[1] > floor + 5:
            drops.pop(i)


def centered(text, y, pen):
    screen.pen = pen
    screen.text(text, (w - screen.measure_text(text)[0]) // 2, y)


def draw():
    screen.pen = ink
    screen.rectangle(screen.clip)
    screen.pen = soil
    screen.rectangle(0, floor, w, h - floor)
    screen.pen = seed
    for sx in range(3, w, 9):
        screen.line(sx, floor + 3, sx + 2, floor + 2)
    if mode == "play":
        for dx, dy, hazard in drops:
            screen.blit(bug if hazard else carrot, vec2(dx - 4, int(dy) - 4))
        screen.blit(rabbit, vec2(int(x) - 9, floor - 18 - (2 if flash > 0 else 0)))
        screen.pen = cream
        screen.text("CARROTS " + str(score), 3, 2)
        text = "LIVES " + str(lives)
        screen.text(text, w - screen.measure_text(text)[0] - 3, 2)
    else:
        screen.blit(rabbit, vec2(w // 2 - 9, 3))
        centered("CARROT CATCH" if mode == "title" else "BUGGED OUT!", 25, orange)
        if mode == "title":
            centered("Tilt or use Left / Right", 47, cream)
            centered("Eat carrots. Dodge bugs.", 61, cream)
        else:
            centered("Carrots eaten: " + str(score), 52, cream)
        centered("SELECT to play", 85, mint)


def update():
    if mode == "play":
        advance(min(0.1, badge.ticks_delta / 1000))
    elif badge.pressed(BUTTON_SELECT):
        start()
    draw()


run(update)
