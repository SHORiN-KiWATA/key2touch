"""Translate one-finger evdev touchpad reports into pointer deltas."""

from evdev import ecodes as e

COUNTS_PER_MM = 12


class TouchpadMotion:
    @classmethod
    def detect(cls, dev):
        caps = dev.capabilities()
        keys = caps.get(e.EV_KEY, ())
        if e.BTN_TOUCH not in keys or e.BTN_TOOL_FINGER not in keys:
            return None
        if e.INPUT_PROP_DIRECT in dev.input_props():
            return None
        axes = dict(caps.get(e.EV_ABS, ()))
        x, y = axes.get(e.ABS_X), axes.get(e.ABS_Y)
        if x and y and x.max > x.min and y.max > y.min:
            return cls(x, y)
        return None

    def __init__(self, x, y):
        # Give equal physical movement on each axis equal weight. For pads
        # without resolution data, use the width of a typical 100 mm pad.
        fallback = (x.max - x.min) / 100
        self.scale_x = COUNTS_PER_MM / (x.resolution or fallback)
        self.scale_y = COUNTS_PER_MM / (y.resolution or fallback)
        self.x, self.y = x.value, y.value
        self.touching = self.one_finger = False
        self.previous = None

    def start(self, dev):
        # Unchanged ABS values are omitted from reports, including the first
        # one after a grab. Start with the current coordinates on both axes.
        self.x = dev.absinfo(e.ABS_X).value
        self.y = dev.absinfo(e.ABS_Y).value
        self.touching = self.one_finger = False
        self.previous = None

    def feed(self, event):
        code, value = event.code, event.value
        if event.type == e.EV_ABS:
            if code == e.ABS_X:
                self.x = value
            elif code == e.ABS_Y:
                self.y = value
            elif code == e.ABS_MT_TRACKING_ID:
                self.previous = None  # contact can change within one report
        elif event.type == e.EV_KEY:
            if code == e.BTN_TOUCH:
                self.touching = bool(value)
            elif code == e.BTN_TOOL_FINGER:
                self.one_finger = bool(value)
        elif event.type == e.EV_SYN:
            if code == e.SYN_DROPPED:
                self.touching = self.one_finger = False
                self.previous = None
            elif code == e.SYN_REPORT:
                previous = self.previous
                self.previous = (self.x, self.y) if self.touching and self.one_finger else None
                if previous is not None and self.previous is not None:
                    x, y = previous
                    return (self.x - x) * self.scale_x, (self.y - y) * self.scale_y
        return None
