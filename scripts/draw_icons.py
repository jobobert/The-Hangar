"""Draws the app's icon set into static/icons/drawn/.

    python scripts/draw_icons.py            (plain Python, no web2py needed)

Every icon is described below as simple shapes on a 48 x 48 grid. The script
traces them with one pen width and a slight wobble so they look hand drawn.
show_icon() in models/m_thehangar.py prefers these over the older files in
static/icons/; delete a drawn icon to get its old version back.

Shapes, separated by |
    M10 10 L.. H.. V.. C.. Z   path, absolute commands only
    @C x y r     circle        @E x y rx ry    ellipse
    @R x y w h r rounded box
Prefix * fills with ink, ! fills with yellow and outlines.
"""
import math, os, random, re

INK, YELLOW, PEN = '#14213a', '#f5b301', 2.7
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'static', 'icons', 'drawn')

LEVER = 'M21 34L19 10C19 6 29 6 29 10L27 34'
TOGGLE = 'M6 40H42|M14 40C14 32 34 32 34 40|' + LEVER
BUBBLE = 'M24 6C46 6 46 36 24 36C21 36 18 36 16 35L7 41L10 31C0 22 6 6 24 6Z|M19 17C19 11 29 11 29 17C29 21 24 20 24 25|*@C 24 30 1.6'
PICTURE = '@R 5 8 38 32 4|@C 16 18 4|M6 35L18 25L25 31L33 21L42 31'
HELI = 'M24 10V16|M6 10H42|M16 24C16 18 20 16 26 16C35 16 41 22 41 28C41 32 38 33 34 33H24C19 33 16 29 16 24Z|M16 22L5 20V14|M31 17V25H41|M21 33V39|M34 33V39|M15 39H40'
RADIO = '@R 7 16 34 26 4|@C 16 27 5|@C 32 27 5|*@C 16 27 1.3|*@C 32 27 1.3|M34 16V5|M20 37H28'
CASE = '@R 5 15 38 26 4|M17 15V9H31V15|M5 26H20|M28 26H43|@R 20 23 8 7 1'
BOOKS = '@R 6 8 9 34 1|@R 15 14 8 28 1|M26 13L34 10L43 40L35 42.5Z|M6 16H15|M15 34H23'
CHECK = 'M7 25L14 19L20 27L35 8L42 14L21 41Z'
BUTTON = 'M8 24C8 2 40 2 40 24Z|M20 24V40|M28 24V40|M6 40H42'
GIMBAL_L = '@C 20 24 15|M32 14C40 10 46 17 45 25C44 34 37 37 32 34'
GIMBAL_R = '@C 28 24 15|M16 14C8 10 2 17 3 25C4 34 11 37 16 34'
BLADE = 'M24 20C17 13 19 4 24 4C29 4 31 13 24 20Z'
TRIM_H, TRIM_V = '@R 4 17 40 14 2', '@R 17 4 14 40 2'

ICONS = {
    'nopicture': PICTURE,

    'action/add': '@C 24 24 19|M24 15V33|M15 24H33',
    'action/subtract': '@C 24 24 19|M15 24H33',
    'action/card': '@R 5 11 38 26 4|M5 19H43|M11 29H19',
    'action/checked': '*' + CHECK,
    'action/unchecked': CHECK,
    'action/delete': 'M9 13H39|M18 13V7H30V13|M12 13L14 42H34L36 13|M20 20V35|M28 20V35',
    'action/details': '@C 14 32 8.5|@C 34 32 8.5|M6.5 28L12 12H19L21 28|M41.5 28L36 12H29L27 28|M19 17H29|M22 31H26',
    'action/edit': 'M7 41L11 29L33 7L41 15L19 37Z|M11 29L19 37|M28 12L36 20',
    'action/help': '@C 24 24 19|M18 19C18 12 30 12 30 19C30 24 24 23 24 29|*@C 24 35 1.6',
    'action/opentab': 'M27 7H41V21|M41 7L23 25|M20 11H7V41H37V28',
    'action/search': '@C 20 20 13|M30 30L42 42',
    'action/warning': '!M24 6L44 40H4Z|M24 18V28|*@C 24 34 1.5',

    'activity/crash': 'M24 34V7|M10 18L24 25L38 18|M17 8L24 11L31 8|M5 41H43|M10 41L15 33|M38 41L33 33|M18 41L20 36|M30 41L28 36',
    'attribute/rotor': '@C 24 22 4|M28 20L44 17V24L28 24|M20 20L4 17V24L20 24|M24 26V41|M16 41H32|M24 18V11',

    'controller/activity': '@R 6 9 36 33 4|M6 18H42|M15 5V13|M33 5V13|M13 26H17|M22 26H26|M31 26H35|M13 34H17|M22 34H26',
    'controller/attachment': 'M32 14L16 30C13 33 17 38 21 34L38 17C44 10 36 3 30 8L11 27C3 35 13 47 21 40L36 25',
    'controller/battery': '@R 5 13 34 22 4|M39 20H43V28H39|*M24 17L15 25H21L19 31L28 23H22Z',
    'controller/component': '@R 13 13 22 22 3|@C 24 24 4|M19 13V6|M29 13V6|M19 42V35|M29 42V35|M13 19H6|M13 29H6|M42 19H35|M42 29H35',
    'controller/diagram': '@R 5 7 14 11 2|@R 29 7 14 11 2|@R 17 31 14 11 2|M19 12H29|M12 18V36H17|M36 18V36H31',
    'controller/hardware': 'M13 5H35V15H13Z|M20 5V15|M28 5V15|M19 15V39L24 43L29 39V15|M19 23L29 19|M19 29L29 25|M19 35L29 31',
    'controller/helicopter': HELI,
    'controller/image': PICTURE,
    'controller/library': BOOKS,
    'controller/model': 'M24 4C27 4 28 8 28 12V18L44 28V32L28 28V37L33 41V44L24 42L15 44V41L20 37V28L4 32V28L20 18V12C20 8 21 4 24 4Z',
    'controller/packingitem': CASE,
    'controller/packinglist': '@R 9 8 30 35 3|@R 17 4 14 8 2|M15 21L17 24L21 18|M26 21H33|M15 32L17 35L21 29|M26 32H33',
    'controller/paint': '@E 24 12 14 5|M10 12V37C10 43 38 43 38 37V12|*M14 17C14 28 19 28 19 23C19 20 23 20 23 24V30C23 34 28 34 28 30V18C22 18.5 18 18 14 17Z',
    'controller/propeller': f'@C 24 24 4|{BLADE}|{BLADE}^120|{BLADE}^240',
    'controller/protocol': '@C 24 18 3.5|M24 22V43|M17 43H31|M16 10C12 15 12 21 16 26|M32 10C36 15 36 21 32 26|M10 5C3 13 3 23 10 31|M38 5C45 13 45 23 38 31',
    'controller/radiochannel': 'M12 6V25|M12 33V42|M24 6V11|M24 19V42|M36 6V29|M36 37V42|@R 7 25 10 8 2|@R 19 11 10 8 2|@R 31 29 10 8 2',
    'controller/relatedmodels': '@C 13 13 8|@C 35 35 8|M19 19L29 29',
    'controller/sailrig': 'M22 4V43|M22 6L40 36H22|M18 12L7 36H18Z|M14 43H31',
    'controller/supportitem': 'M9 26V23C9 2 39 2 39 23V26|@R 5 25 8 13 3|@R 35 25 8 13 3|M39 38C39 43 33 43 28 43|*@C 26 43 1.6',
    'controller/switch': TOGGLE,
    'controller/tag': 'M6 7H24L43 26L27 42L6 23Z|@C 15 16 3',
    'controller/todo': '@R 6 6 9 9 2|@R 6 20 9 9 2|@R 6 34 9 9 2|M22 11H42|M22 25H42|M22 39H42|M8 10L10 12L16 4',
    'controller/tool': 'M40 13L33 20L28 15L35 8C28 4 20 10 22 18L7 33C3 38 10 45 15 41L30 26C38 28 44 20 40 13Z|*@C 12 36 1.2',
    'controller/transmitter': RADIO,
    'controller/url': 'M20 28C15 23 15 19 19 15L26 8C34 2 45 12 38 21L33 26|M28 20C33 25 33 29 29 33L22 40C14 46 3 36 10 27L15 22',
    'controller/wishlist': 'M4 8H10L16 31H38|@C 18 39 3|@C 34 39 3|M29 26C17 18 18 9 24 9C27 9 29 12 29 14C29 12 31 9 34 9C40 9 41 18 29 26Z',
    'controller/wtc': '@E 38 24 5 13|M38 11H10C3 11 3 37 10 37H38|M16 11C12 16 12 32 16 37|*@C 38 24 1.3',

    'library_type/books': BOOKS,
    'library_type/light-bulb': 'M18 32C18 28 11 25 11 17C11 1 37 1 37 17C37 25 30 28 30 32Z|M18 37H30|M21 42H27|M20 17L24 22L28 17|M24 22V32',
    'library_type/scroll': 'M12 6H36V36|M12 6C6 6 6 14 12 14V38C12 44 18 44 18 38V36H42C42 40 40 42 36 42H15|M19 14H30|M19 21H30|M19 28H30',

    'model_control/th-c_controlline': 'M26 7C45 7 45 41 26 41Z|M31 15C36 17 36 31 31 33Z|M26 13H4|M26 35H4',
    'model_control/th-c_freeflight': 'M5 22L43 6L30 41L22 28Z|M43 6L22 28|M22 28V40L27 34',
    'model_control/th-c_other': BUBBLE,
    'model_control/th-c_rc': RADIO,

    'model_powerplant/th-m_electric': '@R 7 9 25 21 3|M32 19H43|M14 9V30|M14 30C14 38 8 36 8 43|M23 30C23 38 29 36 29 43',
    'model_powerplant/th-m_ic': 'M14 6H34|M12 12H36|M14 18H34|M18 6V24|M30 6V24|@R 11 24 26 18 3|@C 24 33 5',
    'model_powerplant/th-m_other': BUBBLE,
    'model_powerplant/th-m_rocket': 'M17 5H31V24H17Z|M17 24L12 33H36L31 24|M18 37L15 44|M24 37V45|M30 37L33 44',
    'model_powerplant/th-m_rubber': 'M5 24C5 9 18 14 24 24C30 34 43 39 43 24C43 9 30 14 24 24C18 34 5 39 5 24Z',
    'model_powerplant/th-m_sail': 'M5 17H28C36 17 36 7 29 7C26 7 24 9 24 11|M5 25H38C46 25 45 36 38 36C35 36 33 34 33 31|M5 33H22C29 33 28 42 22 42C20 42 18 40 18 39',

    'model_type/airplane': '@R 3 14 42 9 4|M20 14V8H28V14|M21 23L23 36|M27 23L25 36|@R 14 36 20 6 3|M16 5H32',
    'model_type/antenna': 'M24 5V43|M8 10H40|M12 18H36|M16 26H32|M16 43H32',
    'model_type/ham-radio': '@R 12 16 24 28 3|M31 16V4|@R 17 21 14 8 1|M18 35H30|M18 39H30',
    'model_type/autogyro': 'M7 6H43|M25 6V17|M11 26C11 19 18 17 26 17H29C35 19 36 30 30 32H17C13 32 11 30 11 26Z|M34 24H44|M44 16V29|M6 17V34|M11 26H6|@C 17 38 3.5|@C 28 38 3.5',
    'model_type/boat': 'M5 32H43L37 42H12Z|M23 32V5|M23 7L39 27H23|M19 13L9 27H19Z',
    'model_type/car': 'M8 34H5V24L13 22L18 11H33L37 22L43 24V34H39|@C 13 35 5|@C 34 35 5|M18 35H29|M13 22H37|M26 11V22',
    'model_type/experimental': 'M18 5H30|M21 5V18L8 39C7 42 9 43 11 43H37C39 43 41 42 40 39L27 18V5|M14 30H34|*@C 21 37 1.5|*@C 29 35 1.3',
    'model_type/helicopter': HELI,
    'model_type/miniature': '@C 24 11 6|M20 17C20 26 16 28 15 35H33C32 28 28 26 28 17|@R 11 35 26 7 2',
    'model_type/multirotor': '@R 18 18 12 12 3|M19 19L10 10|M29 19L38 10|M19 29L10 38|M29 29L38 38|@C 10 10 6|@C 38 10 6|@C 10 38 6|@C 38 38 6',
    'model_type/non-model': 'M24 5L42 14V34L24 43L6 34V14Z|M6 14L24 23L42 14|M24 23V43',
    'model_type/other': BUBBLE,
    'model_type/robot': '@R 11 14 26 20 4|@C 18 22 3|@C 30 22 3|M19 29H29|M24 14V8|*@C 24 6 1.7|M11 21H5V28|M37 21H43V28|M18 34V42H14|M30 34V42H34',
    'model_type/rocket': 'M24 4C32 12 32 22 31 34H17C16 22 16 12 24 4Z|@C 24 18 3.5|M17 25L9 33V40L17 34|M31 25L39 33V40L31 34|M21 39V44|M27 39V44',
    'model_type/rocketglider': 'M4 24C13 18 28 19 40 20V28C28 29 13 30 4 24Z|M19 20L31 5H37L34 19|M19 28L31 43H37L34 29|M44 21V27',
    'model_type/submarine': 'M5 28C5 20 14 20 20 20H34C42 20 43 25 43 28C43 33 40 36 34 36H16C8 36 5 33 5 28Z|M19 20V13H29V20|M24 13V6H30|@C 14 28 2|@C 24 28 2|@C 34 28 2',
    'model_type/train': 'M6 33V20H24V12H40V33Z|M21 7H43|M12 20V11|M8 11H16|@C 12 38 4|@C 24 38 4|@C 36 38 4|@R 29 17 6 7 1',

    'switch/2-Position': TOGGLE,
    'switch/3-Position': TOGGLE + '|M11 32L5 18|M37 32L43 18',
    'switch/6-Position': 'M10 40H44|M18 40C18 32 38 32 38 40|M25 34L23 10C23 6 33 6 33 10L31 34|M14 6C6 9 4 23 10 23C16 23 15 14 10 14C8 14 6 16 6 18',
    'switch/Back': 'M34 42C32 28 26 16 16 8|M14 20L15 7L28 9',
    'switch/Forward': 'M14 6C16 20 22 32 32 40|M34 28L33 41L20 39',
    'switch/Left': 'M43 36L6 14|M10 27L5 13L19 11',
    'switch/Right': 'M5 36L42 14|M38 27L43 13L29 11',
    'switch/Middle': 'M5 18C18 22 30 22 43 18L41 30C30 26 18 26 7 30Z',
    'switch/Up': BUTTON,
    'switch/Momentary': BUTTON,
    'switch/Latching': BUTTON + '|M33 30H43V35',
    'switch/Down': 'M4 16C10 33 38 33 44 16C32 23 16 23 4 16Z|M20 29V40|M28 29V40|M6 40H42',
    'switch/Gimbal-Left-Horizontal': GIMBAL_L + '|M5 24H35',
    'switch/Gimbal-Left-Vertical': GIMBAL_L + '|M20 9V39',
    'switch/Gimbal-Right-Horizontal': GIMBAL_R + '|M13 24H43',
    'switch/Gimbal-Right-Vertical': GIMBAL_R + '|M28 9V39',
    'switch/Rotary': '@C 21 27 16|M25 23L41 6|*@C 21 27 1.6',
    'switch/Slider': 'M9 6V42|M18 6C35 14 35 34 18 42|M23 27L43 12',
    'switch/Trim-Horizontal-Left': TRIM_H + '|*@R 4 17 13 14 1',
    'switch/Trim_Horizontal': TRIM_H + '|*@R 17 17 14 14 1',
    'switch/Trim-Horizontal-Right': TRIM_H + '|*@R 31 17 13 14 1',
    'switch/Trim-Vertical-Up': TRIM_V + '|*@R 17 4 14 13 1',
    'switch/Trim-Vertical': TRIM_V + '|*@R 17 17 14 14 1',
    'switch/Trim-Vertical-Down': TRIM_V + '|*@R 17 31 14 13 1',
}

# Only ever shown on a solid red button.
WHITE = {'action/delete'}


def to_path(shape):
    """Turn @C, @E and @R into path text; k is the circle-to-curve constant."""
    if not shape.startswith('@'):
        return shape
    n = [float(v) for v in shape[2:].split()]
    if shape[1] in 'CE':
        x, y, rx, ry = n if shape[1] == 'E' else (n[0], n[1], n[2], n[2])
        a, b, k = rx, ry, .5523
        return (f'M{x} {y-b}C{x+k*a} {y-b} {x+a} {y-k*b} {x+a} {y}C{x+a} {y+k*b} {x+k*a} {y+b} {x} {y+b}'
                f'C{x-k*a} {y+b} {x-a} {y+k*b} {x-a} {y}C{x-a} {y-k*b} {x-k*a} {y-b} {x} {y-b}Z')
    x, y, w, h, r = n
    X, Y = x + w, y + h
    return (f'M{x+r} {y}H{X-r}C{X} {y} {X} {y} {X} {y+r}V{Y-r}C{X} {Y} {X} {Y} {X-r} {Y}'
            f'H{x+r}C{x} {Y} {x} {Y} {x} {Y-r}V{y+r}C{x} {y} {x} {y} {x+r} {y}Z')


def trace(path):
    """Points about one unit apart along the path, and whether it is closed."""
    pts, closed, x, y = [], False, 0, 0
    def line(X, Y):
        steps = max(1, round(math.hypot(X - x, Y - y) / 1.2))
        pts.extend((x + (X - x) * i / steps, y + (Y - y) * i / steps) for i in range(1, steps + 1))
    for cmd, args in re.findall(r'([MLHVCZ])([^MLHVCZ]*)', path):
        n = [float(v) for v in re.findall(r'-?[\d.]+', args)]
        if cmd == 'M':
            x, y = n; pts.append((x, y)); start = (x, y)
        elif cmd in 'LHV':
            X, Y = n if cmd == 'L' else (n[0], y) if cmd == 'H' else (x, n[0])
            line(X, Y); x, y = X, Y
        elif cmd == 'C':
            a, b, c, d, X, Y = n
            size = math.hypot(a - x, b - y) + math.hypot(c - a, d - b) + math.hypot(X - c, Y - d)
            steps = max(3, round(size / 1.2))
            for i in range(1, steps + 1):
                t = i / steps; s = 1 - t
                pts.append((s**3*x + 3*s*s*t*a + 3*s*t*t*c + t**3*X, s**3*y + 3*s*s*t*b + 3*s*t*t*d + t**3*Y))
            x, y = X, Y
        else:
            line(*start); x, y = start; closed = True
    return pts, closed


def draw(name, spec):
    rnd = random.Random(name)          # same icon, same wobble, every run
    p = [rnd.uniform(0, 6.28) for _ in range(6)]
    def wobble(x, y):                  # depends on place, so joined lines stay joined
        return (x + .5 * math.sin(y / 5.5 + p[0]) + .3 * math.sin((x + y) / 3.4 + p[1]),
                y + .5 * math.sin(x / 5.5 + p[2]) + .3 * math.sin((x - y) / 3.4 + p[3]))
    ink = '#ffffff' if name in WHITE else INK
    out = []
    for shape in spec.split('|'):
        fill = shape[0] if shape[0] in '*!' else ''
        shape, _, turn = shape.lstrip('*!').partition('^')
        pts, closed = trace(to_path(shape))
        if turn:
            t = math.radians(float(turn)); c, s = math.cos(t), math.sin(t)
            pts = [(24 + (x-24)*c - (y-24)*s, 24 + (x-24)*s + (y-24)*c) for x, y in pts]
        pts = [wobble(x, y) for x, y in pts]
        if closed and not fill and len(pts) > 16:
            # The pen overruns where it started, a touch off the first line.
            pts += [(x + .5, y + .6) for x, y in pts[1:4]]
        d = 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in pts)
        colour = {'*': ink, '!': YELLOW}.get(fill)
        out.append(f'<path d="{d}"' + (f' fill="{colour}"' if colour else '') + '/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48" fill="none" '
            f'stroke="{ink}" stroke-width="{PEN}" stroke-linecap="round" stroke-linejoin="round">'
            + ''.join(out) + '</svg>\n')


if __name__ == '__main__':
    for name, spec in ICONS.items():
        path = os.path.join(OUT, *name.split('/')) + '.svg'
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(draw(name, spec))
    print(len(ICONS), 'icons drawn')
