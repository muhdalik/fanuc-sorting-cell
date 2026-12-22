# FANUC LR Mate 200iD sorting cell

A simulated robot cell that sorts coloured boxes. You type what you want in plain English, a camera finds the boxes, and the robot puts each one in its own bin.

![The robot sorting boxes from typed orders](demo/demo.gif)

The clip above runs at double speed. [Watch the full video](demo/fanuc_sorting_cell_demo.mp4) (48 seconds, with captions).

**This is a simulation in RoboDK.** It has not been run on a real robot.

## Why I built it

I am moving into robotics and wanted to learn how a FANUC arm really works: joints, frames, tool points, moves and safety. I built the cell step by step in RoboDK, using Claude as an AI coach and coding assistant.

## How it works

```mermaid
flowchart LR
    A[Typed order] --> B[AI fills in<br/>an order slip]
    B --> C{Program<br/>checks the slip}
    C -->|not allowed| D[Refused,<br/>nothing is picked]
    C -->|ok| E[Camera photo:<br/>find each colour]
    E --> F[Robot picks the box<br/>and drops it in its bin]
```

1. **The AI never moves the robot.** It only returns a list of colours. The list can hold nothing except Blue, Green and Orange, and the program checks it again before any pick.
2. **The camera finds the boxes.** The arm moves out of the way, the camera takes a photo, and each colour is found by comparing the red, green and blue values of every pixel. The centre of those pixels is the centre of the box.
3. **Pixels become millimetres.** The camera hangs 800 mm above the table and sees 2 × 800 × tan(15°) = 429 mm from top to bottom.
4. **The robot does the pick.** Joint moves between places, straight-line moves down to the box and back up.

| You type | What happens |
|---|---|
| `sort everything except green` | Sorts blue and orange |
| `throw the green box at the wall` | Refused, the box stays where it is |
| `now put the green one away` | Sorts green |

## How accurate is the camera?

I placed the three boxes at 20 random layouts and compared the camera's answer with the true position (`measure_camera.py`):

| Boxes found | Average error | Largest error |
|---|---|---|
| 60 of 60 | 0.7 mm | 1.0 mm |

The simulated camera has perfect light and no lens distortion, so a real one would do worse.

## Problems I ran into

| Problem | Cause | Fix |
|---|---|---|
| The camera could not see the box | The robot's own arm was in the way | Move the arm to a photo position first |
| Positions were off by 8 mm | The camera sees the top of the box, which is 62 mm closer than the table | Use the scale at the height of the box top |
| The robot was seen as an orange box | Yellow also has much more red than blue | Give the orange test an upper limit |
| A box would be dropped on another box | Both colours used the same drop point | One bin for each colour |
| One drop point put the wrist almost straight | Close to a singularity, where joint speeds jump | Choose points where joint 5 stays bent |

## In a real cell

| In this simulation | On a real robot |
|---|---|
| RoboDK camera | A 2D vision camera, calibrated to the robot |
| Attach and detach the box | A gripper output, such as `RO[1]=ON` and `OFF` |
| Python moves the arm | A program on the FANUC controller |
| No people nearby | Guarding, interlocks and a risk assessment |

## Run it

You need [RoboDK](https://robodk.com/download), Python 3.10 or newer and an [Anthropic API key](https://platform.claude.com/).

```
pip install -r requirements.txt
```

1. Open `cell/sorting_cell.rdk` in RoboDK.
2. Double-click **Camera 1** and make its window about half the screen.
3. Put your key in an environment variable called `FANUC_CELL_API_KEY`.
4. Run `python sort_cell.py` and type an order.

`python measure_camera.py` repeats the accuracy test and needs no key.

## What's next

- Check reach and joint limits for every pick before moving
- Export the pick as a FANUC LS program

Built by [Muhammed Ali Kakkatt](https://github.com/muhdalik). FANUC and LR Mate are trademarks of FANUC. This project is not connected to or endorsed by FANUC.
