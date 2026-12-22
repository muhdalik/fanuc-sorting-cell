"""Compare where the camera says each box is with where it really is, over random layouts."""
import statistics

import sort_cell as cell

LAYOUTS = 20
cell.cam.setParam('Open', 1)
errors, missed = [], 0
for _ in range(LAYOUTS):
    real = cell.scatter_boxes()
    found = cell.look()
    for colour, (x, y) in real.items():
        if colour not in found:
            missed += 1
            continue
        fx, fy = found[colour]
        errors.append(((fx - x) ** 2 + (fy - y) ** 2) ** 0.5)
print(f'{LAYOUTS} layouts, {len(errors)} boxes found, {missed} missed')
print(f'average error {statistics.mean(errors):.1f} mm, largest {max(errors):.1f} mm')
