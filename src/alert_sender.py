"""The sending part of public alerts, kept apart on purpose.

ONLY A SIMULATION. Nothing here calls, texts or alerts anybody, and nothing in this project may do so without written
permission from the authority concerned. A real service would be another class with the same two methods, given to
Workflow(sender=...). Do not add one without that permission.
"""


class SimulatedSender:
    name, simulated = "SIMULATED", True

    def start(self, alert):
        """alert: id, area, text. Returns how it was "sent": to nobody."""
        return {"channel": self.name, "simulated": True, "people_reached": 0}

    def stop(self, alert):
        return {"channel": self.name, "simulated": True}
