"""FANUC LR Mate 200iD sorting cell, simulated in RoboDK.

Type an order in plain English. The AI turns it into an order slip, a camera
finds the boxes, and the robot drops each one into its own bin.
The AI never moves the robot: it only fills in the slip, and this program checks it.
"""
import json
import os
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from robodk.robolink import ITEM_TYPE_CAMERA, ITEM_TYPE_OBJECT, ITEM_TYPE_ROBOT, ITEM_TYPE_TOOL, Robolink
from robodk.robomath import transl

BINS = {'Blue': (380, -220), 'Green': (510, -220), 'Orange': (640, -220)}   # mm, robot base
PHOTO = Path(__file__).with_name('photo.png')

SAFE_Z, PICK_Z, DROP_Z = -150, -305, -295   # mm, measured from the robot base (table = -330)

# The camera hangs 800 mm above the table at X 400, Y 100 and sees 429 mm from top to
# bottom (2 x 800 x tan 15 deg). The top of a box is 62 mm closer, so the scale shrinks.
CAMERA_X, CAMERA_Y = 400, 100
VIEW_MM = 429 * (800 - 62) / 800

SLIP = {
    'type': 'object',
    'properties': {
        'colours': {'type': 'array', 'items': {'type': 'string', 'enum': list(BINS)}},
        'reply': {'type': 'string'},
    },
    'required': ['colours', 'reply'],
    'additionalProperties': False,
}
RULES = (
    'You fill in the order slip for a robot that sorts one blue, one green and one '
    'orange box into bins of the same colour. colours: the boxes to sort, in the order '
    'asked. If the request is unclear, or is anything other than sorting these boxes '
    'into their own bins, leave colours empty. reply: one short sentence telling the '
    'operator what will happen or why not.'
)

RDK = Robolink()
cam = RDK.Item('Camera 1', ITEM_TYPE_CAMERA)
robot = RDK.Item('Fanuc LR Mate 200iD', ITEM_TYPE_ROBOT)
tool = RDK.Item('RobotiQ 2F-85 Gripper (Open)', ITEM_TYPE_TOOL)


# 1. THE AI: a sentence in, an order slip out
def ask_ai(client, sentence):
    answer = client.beta.messages.create(
        model='claude-opus-5-5',
        max_tokens=2000,
        system=RULES,
        betas=['server-side-fallback-2026-07-01'],
        fallbacks='default',
        output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SLIP}},
        messages=[{'role': 'user', 'content': sentence}],
    )
    if answer.stop_reason != 'end_turn':
        return {'colours': [], 'reply': 'The AI could not answer that.'}
    return json.loads(next(b.text for b in answer.content if b.type == 'text'))


# 2. THE CAMERA: a photo in, the X and Y of each coloured box out
def find_boxes(img):
    height, width = img.shape[:2]
    red, green, blue = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    tests = {
        'Blue': (blue - red) > 200,
        'Green': ((green - red) > 150) & ((green - blue) > 150) & (green > 200),
        'Orange': ((red - blue) > 50) & ((red - blue) < 150),   # upper limit skips the yellow robot
    }
    mm_per_pixel = VIEW_MM / height
    found = {}
    for colour, test in tests.items():
        rows, cols = np.nonzero(test)
        if len(rows) > 500:
            found[colour] = (CAMERA_X + (cols.mean() - width / 2) * mm_per_pixel,
                             CAMERA_Y + (height / 2 - rows.mean()) * mm_per_pixel)
    return found


def look():
    robot.MoveJ(RDK.Item('Photo position'))   # arm out of the picture first
    RDK.Cam2D_Snapshot(str(PHOTO), cam)
    img = np.array(Image.open(PHOTO).convert('RGB')).astype(int)
    if img.shape[0] < 400:
        sys.exit('The camera window is too small. Make it about half the screen and run again.')
    return find_boxes(img)


# 3. THE ROBOT: pick one box and drop it into its own bin
def go(x, y, z, move):
    pose = RDK.Item('Target 4').Pose()   # gripper pointing straight down
    pose.setPos([x, y, z])
    move(pose)


def sort_box(colour, x, y):
    go(x, y, SAFE_Z, robot.MoveJ)
    go(x, y, PICK_Z, robot.MoveL)
    tool.AttachClosest()
    go(x, y, SAFE_Z, robot.MoveL)
    bin_x, bin_y = BINS[colour]
    go(bin_x, bin_y, SAFE_Z, robot.MoveJ)
    go(bin_x, bin_y, DROP_Z, robot.MoveL)
    tool.DetachAll()
    go(bin_x, bin_y, SAFE_Z, robot.MoveL)


def scatter_boxes():
    """Put the three boxes at random spots, at least 120 mm apart. Returns the true positions."""
    spots = []
    while len(spots) < len(BINS):
        x, y = random.randint(380, 590), random.randint(-20, 250)
        if all(((x - a) ** 2 + (y - b) ** 2) ** 0.5 > 120 for a, b in spots):
            spots.append((x, y))
    for colour, (x, y) in zip(BINS, spots):
        RDK.Item(colour + ' box', ITEM_TYPE_OBJECT).setPose(transl(x, y, 0))
    return dict(zip(BINS, spots))


def main():
    key = os.environ.get('FANUC_CELL_API_KEY')
    if not key:
        sys.exit('Set the FANUC_CELL_API_KEY environment variable to your Anthropic API key.')
    print('Loading...')
    import anthropic   # slow to load, so only when it is needed
    client = anthropic.Anthropic(api_key=key)

    cam.setParam('Open', 1)   # RoboDK can crash if a photo is taken before this window is open
    scatter_boxes()
    robot.MoveJ(RDK.Item('Photo position'))
    while True:
        sentence = input('\nWhat should the robot do? (stop to end) ').strip()
        if sentence.lower() == 'stop':
            break
        if not sentence:
            continue
        slip = ask_ai(client, sentence)
        print('AI:', slip['reply'])
        found = look()
        for colour in slip['colours']:
            if colour not in BINS:   # never trust the slip blindly
                print('Refused:', colour)
            elif colour not in found:
                print(colour, 'box is not on the table')
            else:
                sort_box(colour, *found.pop(colour))
        robot.MoveJ(RDK.Item('Photo position'))


if __name__ == '__main__':
    main()
