# SPDX-License-Identifier: GPL-3.0-or-later
"""The green chair: velvet, dark green lacquer and a little brass. Its seat folds up like in a theatre."""

import math

from kit import ball, brass, cushion, empty, lacquer, plate, rod, tube, velvet, word


def chair(parent=None, fold=0.0, number="F6", cloth=None):
    """`fold` is how far the seat is folded up, from 0 (ready to sit) to 1. Its front looks at the audience, along minus y."""
    root = empty(parent)
    cloth, metal, dark = cloth or velvet(), brass(), lacquer()
    # the back: seven soft channels in a shell
    back = empty(root, at=(0, 0.21, 0.40), turn=(-11, 0, 0))
    count, wide = 7, 0.56
    for n in range(count):
        x = (n - (count - 1) / 2) / ((count - 1) / 2)
        high = 0.66 - 0.085 * x * x
        cushion((x * wide / 2 * 0.86, -0.045 * x * x, high / 2), (wide / count * 1.13, 0.115, high), cloth, back, turn=(0, 0, 9 * x), round_=0.46, soft=2)
    top = [(math.sin(a) * 0.292, 0.47 + 0.215 * math.cos(a) ** 0.62) for a in (math.radians(d) for d in range(-88, 89, 8))]
    shell = [(-0.262, 0.0, 0), (-0.292, 0.12), (-0.296, 0.30), *top, (0.296, 0.30), (0.292, 0.12), (0.262, 0.0, 0)]
    plate(shell, 0.035, dark, back, at=(0, 0.062, 0), edge=0.012)
    tube([(point[0] * 1.012, 0.043, point[1] * 1.008) for point in shell[1:-1]], 0.0055, metal, back)
    word(number, 0.085, metal, back, at=(0, 0.095, 0.50), turn=(90, 0, 180), thick=0.003)
    # the seat turns around its hinge
    hinge = empty(root, at=(0, 0.17, 0.43), turn=(68 * fold, 0, 0))
    cushion((0, -0.235, 0.0), (0.50, 0.47, 0.135), cloth, hinge, round_=0.47, soft=2, puff=0.10)
    rim = [(-0.235, -0.02), (-0.24, -0.30), (-0.20, -0.445), (0, -0.475), (0.20, -0.445), (0.24, -0.30), (0.235, -0.02)]
    tube([(x, y, -0.012) for x, y in rim], 0.008, cloth, hinge)
    cushion((0, -0.225, -0.072), (0.45, 0.40, 0.03), dark, hinge, round_=0.4, soft=1)
    # the sides
    for side in (-1, 1):
        x = 0.325 * side
        cushion((x, -0.03, 0.44), (0.062, 0.40, 0.33), dark, root, round_=0.35, soft=2)
        cushion((x, -0.045, 0.635), (0.095, 0.45, 0.075), cloth, root, round_=0.48, soft=2, puff=0.06)
        ball((x, -0.262, 0.628), (0.027, 0.012, 0.027), metal, root)
        rod((x, -0.03, 0.30), (x, -0.03, 0.035), 0.026, metal, root, thin=0.02)
        cushion((x, -0.03, 0.018), (0.075, 0.34, 0.036), dark, root, round_=0.45, soft=1)
        rod((x * 0.93, 0.17, 0.43), (x * 1.06, 0.17, 0.43), 0.022, metal, root)
    rod((-0.32, 0.17, 0.40), (0.32, 0.17, 0.40), 0.014, dark, root)
    return root


def spin(root, degrees):
    root.rotation_euler = (0, 0, math.radians(degrees))
