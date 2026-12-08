import unittest

import cv2
import numpy as np

from main import (
    DATASET,
    DEFAULT_SEED,
    GAUSSIAN_STDDEV,
    denoise,
    generate_samples,
    geometric_mean_filter,
    measure_quality,
)


class TestSampleGenerator(unittest.TestCase):
    def test_rgb_conversion_and_gaussian_noise(self):
        rgb = np.full((256, 256, 3), (255, 0, 0), dtype=np.uint8)
        images = [("red", rgb)]
        sample = next(generate_samples(images))
        repeat = next(generate_samples(images))

        np.testing.assert_array_equal(sample.clean, np.full((256, 256), 76, dtype=np.uint8))
        np.testing.assert_array_equal(sample.noise, repeat.noise)
        np.testing.assert_array_equal(sample.noisy, repeat.noisy)
        self.assertAlmostEqual(float(sample.noise.mean()), 0.0, delta=0.1)
        self.assertAlmostEqual(float(sample.noise.std()), GAUSSIAN_STDDEV, delta=0.1)
        self.assertLess(sample.noisy.min(), 76)
        self.assertGreater(sample.noisy.max(), 76)
        np.testing.assert_array_equal(rgb, np.full((256, 256, 3), (255, 0, 0), dtype=np.uint8))

    def test_noise_saturates_at_uint8_limits(self):
        rgb = np.zeros((32, 32, 3), dtype=np.uint8)
        rgb[16:] = 255
        sample = next(generate_samples([("black and white", rgb)]))

        self.assertEqual(sample.noisy.dtype, np.uint8)
        expected = np.clip(np.rint(sample.clean + sample.noise), 0, 255).astype(np.uint8)
        np.testing.assert_array_equal(sample.noisy, expected)


class TestDenoising(unittest.TestCase):
    def test_opencv_filters(self):
        noisy = np.random.default_rng(DEFAULT_SEED).integers(0, 256, (32, 32), dtype=np.uint8)
        results = denoise(noisy)
        expected = {
            "Усреднение 3 x 3": cv2.blur(noisy, (3, 3)),
            "Медианный 3 x 3": cv2.medianBlur(noisy, 3),
            "Гауссов 5 x 5": cv2.GaussianBlur(noisy, (5, 5), sigmaX=0.8),
            "Нелокальное усреднение": cv2.fastNlMeansDenoising(noisy, h=GAUSSIAN_STDDEV),
        }
        self.assertEqual(results.keys(), expected.keys())
        for method, image in results.items():
            with self.subTest(method=method):
                np.testing.assert_array_equal(image, expected[method])

    def test_ssim_above_threshold_for_each_image_and_filter(self):
        for seed in (DEFAULT_SEED, 2024):
            samples = list(generate_samples(seed=seed))
            self.assertEqual([sample.name for sample in samples], list(DATASET))
            for sample in samples:
                _, noisy_ssim = measure_quality(sample.clean, sample.noisy)
                for method, restored in denoise(sample.noisy).items():
                    with self.subTest(seed=seed, image=sample.name, method=method):
                        self.assertEqual(restored.shape, sample.clean.shape)
                        self.assertEqual(restored.dtype, np.uint8)
                        _, ssim = measure_quality(sample.clean, restored)
                        self.assertGreater(ssim, 0.9)
                        self.assertGreater(ssim, noisy_ssim)

    def test_geometric_mean_is_written_to_center(self):
        image = np.full((3, 3), 4, dtype=np.uint8)
        image[1, 1] = 128
        expected = image.copy()
        expected[1, 1] = 6
        np.testing.assert_array_equal(geometric_mean_filter(image), expected)


if __name__ == "__main__":
    unittest.main()
