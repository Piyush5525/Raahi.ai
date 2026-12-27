"""The sending part of public alerts, kept apart on purpose.

ONLY A SIMULATION. Nothing here calls, texts or alerts anybody, and nothing in this project may do so without written
permission from the authority concerned. A real service would be another class with the same three methods, given to
Workflow(sender=...). Do not add one without that permission.
"""


class SimulatedSender:
    name, simulated = "SIMULATED", True

    def start(self, alert, warned=()):
        """alert: id, area, text. warned: centres of the areas warned earlier in this trip, whose people must not be
        warned again. Returns how it was "sent": to nobody."""
        return {"channel": self.name, "simulated": True, "people_reached": 0}

    def move(self, alert, warned=()):
        """The same alert, a little farther on. Only people in the new part would be warned."""
        return {"channel": self.name, "simulated": True, "people_reached": 0}

    def stop(self, alert):
        return {"channel": self.name, "simulated": True}
