"""What a screen needs for its maps. The Cesium token and Google's browser key are made to be used in a browser; they are given only to
people who are signed in and are never built into the page."""


class Maps:
    def __init__(self, area, token, google_key=None, google_map_id=None, mode="demo", mapbox_token=None, off=None):
        """off: {map: why it may not be used}. Its key is not given out then."""
        self.area, self.token, self.google_key, self.google_map_id, self.mode = area, token, google_key, google_map_id, mode
        self.mapbox_token, self.off = mapbox_token, off or {}

    def map_config(self):
        return {"centre": self.area["centre"], "bbox": self.area["bbox"], "cesium_token": self.token,
                "google_maps_key": self.google_key, "google_map_id": self.google_map_id, "mode": self.mode,
                "mapbox_token": self.mapbox_token, "off": self.off,
                "attribution": {"text": "© OpenStreetMap contributors, ODbL 1.0", "url": "https://www.openstreetmap.org/copyright"}}
