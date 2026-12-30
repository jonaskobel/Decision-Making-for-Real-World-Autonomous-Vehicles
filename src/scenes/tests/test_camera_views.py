"""Behavior of optional side views at causal sample cutoffs."""

from io import BytesIO
import unittest

from PIL import Image

from scenes.io.camera_views import CameraViews, side_image_filename
from scenes.tests.fixtures import camera_message

TIME = 10_000_000_000
TOPICS = {
    "front_left": "/camera/front_left/image",
    "front_right": "/camera/front_right/image",
    "rear_left": "/camera/rear_left/image",
    "rear_right": "/camera/rear_right/image",
}


class CameraViewsTests(unittest.TestCase):
    """Missing optional views do not change other views or front-camera policy."""

    def test_all_views_export_independent_metadata_and_rgb_jpegs(self):
        """Every configured view retains its own frame identity and image file."""
        views = CameraViews(TOPICS, 0.5)
        for index, (role, topic) in enumerate(TOPICS.items()):
            message = camera_message(TIME - index * 10_000_000, topic)
            message.data.header.frame_id = role + "_optical"
            views.add(message)

        metadata, images = views.select(TIME, set(TOPICS.values()))

        self.assertEqual(set(images), set(TOPICS))
        for role in TOPICS:
            entry = metadata[role]
            self.assertEqual(entry["status"], "available")
            self.assertIsNone(entry["reason"])
            self.assertEqual(entry["topic"], TOPICS[role])
            self.assertEqual(entry["frame_id"], role + "_optical")
            self.assertEqual(entry["file"], f"camera_{role}.jpg")
            self.assertGreaterEqual(entry["age_s"], 0)
            self.assertGreaterEqual(entry["received_age_s"], 0)
            with Image.open(BytesIO(images[role])) as image:
                self.assertEqual(image.format, "JPEG")
                self.assertEqual(image.mode, "RGB")
                self.assertEqual(image.size, (64, 32))

    def test_missing_view_does_not_discard_an_available_view(self):
        """One absent recorded channel is represented without inventing pixels."""
        views = CameraViews(TOPICS, 0.5)
        views.add(camera_message(TIME, TOPICS["front_left"]))

        metadata, images = views.select(TIME, {TOPICS["front_left"]})

        self.assertEqual(set(images), {"front_left"})
        self.assertEqual(metadata["front_right"]["reason"], "missing_topic")
        self.assertEqual(metadata["front_right"]["status"], "missing")
        self.assertIsNone(metadata["front_right"]["source_time_ns"])
        self.assertIsNone(metadata["front_right"]["frame_id"])
        self.assertNotIn("file", metadata["front_right"])

    def test_recorded_topic_without_frame_is_not_reported_as_unrecorded(self):
        """Availability is independent of whether a suitable frame was received."""
        views = CameraViews({"front_left": TOPICS["front_left"]}, 0.5)
        metadata, images = views.select(TIME, {TOPICS["front_left"]})
        self.assertEqual(images, {})
        self.assertEqual(metadata["front_left"]["reason"], "no_fresh_frame")

    def test_stale_or_future_source_and_receipt_never_supply_an_image(self):
        """Both independent timestamps must be inside the inclusive age limit."""
        cases = {
            "stale_source": (TIME, TIME - 500_000_001),
            "stale_receipt": (TIME - 500_000_001, TIME - 100_000_000),
            "future_source": (TIME, TIME + 1),
            "future_receipt": (TIME + 1, TIME),
        }
        topic = TOPICS["rear_left"]
        for name, (received, source) in cases.items():
            with self.subTest(name=name):
                views = CameraViews({"rear_left": topic}, 0.5)
                views.add(camera_message(received, topic, source))
                metadata, images = views.select(TIME, {topic})
                self.assertEqual(images, {})
                self.assertEqual(metadata["rear_left"]["reason"], "no_fresh_frame")
                self.assertNotIn("file", metadata["rear_left"])

    def test_exact_age_boundary_is_available(self):
        """A frame exactly max_age_s old is accepted without rounding."""
        topic = TOPICS["front_right"]
        views = CameraViews({"front_right": topic}, 0.5)
        views.add(camera_message(TIME - 500_000_000, topic))
        metadata, images = views.select(TIME)
        self.assertEqual(set(images), {"front_right"})
        self.assertEqual(metadata["front_right"]["age_s"], 0.5)
        self.assertEqual(metadata["front_right"]["received_age_s"], 0.5)

    def test_inadmissible_corrupt_image_is_not_decoded(self):
        """Future pixels cannot cause a decoding failure at an earlier cutoff."""
        topic = TOPICS["rear_right"]
        views = CameraViews({"rear_right": topic}, 0.5)
        message = camera_message(TIME, topic, TIME + 1)
        message.data.data = b"not an image"
        views.add(message)
        metadata, images = views.select(TIME)
        self.assertEqual(images, {})
        self.assertEqual(metadata["rear_right"]["status"], "missing")

    def test_selected_corrupt_image_has_view_context(self):
        """Corrupt fresh data remains a technical error with its cause preserved."""
        topic = TOPICS["front_left"]
        views = CameraViews({"front_left": topic}, 0.5)
        message = camera_message(TIME, topic)
        message.data.data = b"not an image"
        views.add(message)
        with self.assertRaisesRegex(ValueError, "side camera front_left") as error:
            views.select(TIME)
        self.assertIsNotNone(error.exception.__cause__)

    def test_latest_source_wins_over_latest_receipt(self):
        """An out-of-order source timestamp cannot replace a newer measurement."""
        topic = TOPICS["front_left"]
        views = CameraViews({"front_left": topic}, 0.5)
        views.add(camera_message(TIME - 100_000_000, topic, TIME - 200_000_000))
        views.add(camera_message(TIME - 50_000_000, topic, TIME - 300_000_000))
        metadata, _ = views.select(TIME)
        self.assertEqual(
            metadata["front_left"]["source_time_ns"], str(TIME - 200_000_000)
        )
        self.assertEqual(
            metadata["front_left"]["received_time_ns"], str(TIME - 100_000_000)
        )

    def test_equal_source_uses_latest_admissible_receipt(self):
        """The existing front-camera tie-breaking rule is reused for side views."""
        topic = TOPICS["front_right"]
        views = CameraViews({"front_right": topic}, 0.5)
        views.add(camera_message(TIME - 100_000_000, topic, TIME - 200_000_000))
        views.add(camera_message(TIME - 50_000_000, topic, TIME - 200_000_000))
        metadata, _ = views.select(TIME)
        self.assertEqual(
            metadata["front_right"]["received_time_ns"], str(TIME - 50_000_000)
        )

    def test_non_rgb_source_preserves_dimensions_and_becomes_rgb_jpeg(self):
        """Image normalization adds no crop, rotation or resize."""
        topic = TOPICS["rear_left"]
        views = CameraViews({"rear_left": topic}, 0.5)
        message = camera_message(TIME, topic)
        pixels = BytesIO()
        Image.new("L", (41, 23), 100).save(pixels, "PNG")
        message.data.data = pixels.getvalue()
        message.data.format = "png"
        views.add(message)
        _, images = views.select(TIME)
        with Image.open(BytesIO(images["rear_left"])) as image:
            self.assertEqual(image.mode, "RGB")
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(image.size, (41, 23))

    def test_unrelated_front_topic_is_ignored(self):
        """The collection does not silently assume ownership of the front camera."""
        views = CameraViews(TOPICS, 0.5)
        views.add(camera_message(TIME, "/camera/front/image"))
        metadata, images = views.select(TIME)
        self.assertEqual(images, {})
        self.assertTrue(
            all(entry["status"] == "missing" for entry in metadata.values())
        )

    def test_empty_configuration_is_supported(self):
        """Side-camera recording can be disabled without changing legacy output."""
        self.assertEqual(CameraViews({}, 0.5).select(TIME), ({}, {}))

    def test_invalid_wiring_and_unsafe_filenames_are_rejected(self):
        """Only explicit side roles and unique absolute topics can create files."""
        for role in ("front", "../escape", "rear_left/escape", ""):
            with self.subTest(role=role), self.assertRaises(ValueError):
                side_image_filename(role)
        for topic in ("", "relative/image", "/", "/bad topic", "/double//slash", None):
            with self.subTest(topic=topic), self.assertRaises(ValueError):
                CameraViews({"front_left": topic}, 0.5)
        with self.assertRaises(ValueError):
            CameraViews({"front_left": "/same", "rear_left": "/same"}, 0.5)
        for age in (0, -1, float("nan"), float("inf"), True, 1e-12):
            with self.subTest(age=age), self.assertRaises(ValueError):
                CameraViews(TOPICS, age)

    def test_wiring_is_copied_and_cannot_be_mutated_after_construction(self):
        """Caller configuration changes cannot redirect an existing buffer."""
        topics = {"front_left": TOPICS["front_left"]}
        views = CameraViews(topics, 0.5)
        topics["front_left"] = "/other"
        self.assertEqual(views.topics["front_left"], TOPICS["front_left"])
        with self.assertRaises(TypeError):
            views.topics["front_left"] = "/other"


if __name__ == "__main__":
    unittest.main()
