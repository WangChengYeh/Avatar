"""one coefficient for how hard every check of the flow is (the user, 2026-12-01: "整個flow要有一個check rule 容易 or 困難的
係數，1就是原來的，2就是規格放寬2倍，0.5 就是更窄一倍，我們可以從4倍check 過了，換2倍check，再1倍check，甚至不夠要更嚴0.8").

1 is the limits as they are written. 2 lets everything be twice as far off; 0.5 half as far. It is read from the
environment (AVATAR_EASE), so that the checkers run_all starts and the stage checks next_step runs share one value;
next_step sets it from the avatar's order ({"ease": [4, 2, 1]}: the rungs, taken one after the other as each is passed).

le(x): a limit of the kind "at most x" (mm, %, degrees off): x times the coefficient.
ge(x): a limit of the kind "at least x of the whole" (an overlap of 0.95, a cover of 97 %): what may be missing, 1 - x,
       times the coefficient, never below nothing."""
import os


def value():
    try:
        k = float(os.environ.get('AVATAR_EASE') or 1)
    except ValueError:
        k = 1.0
    return k if k > 0 else 1.0


def le(x):
    return x * value()


def ge(x, full=1.0):
    return max(0.0, full - (full - x) * value())
