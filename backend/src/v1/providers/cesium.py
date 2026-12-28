"""What a screen needs for its map. The Cesium token is made to be used in a browser; it is given only to people who are signed in
and is never built into the page."""


class Maps:
    def __init__(self, area, token):
        self.area, self.token = area, token

    def map_config(self):
        return {"centre": self.area["centre"], "bbox": self.area["bbox"], "cesium_token": self.token,
                "attribution": {"text": "© OpenStreetMap contributors, ODbL 1.0", "url": "https://www.openstreetmap.org/copyright"}}
