import argparse
from dataclasses import dataclass
from pathlib import Path
import cv2
import matplotlib.pyplot as plt
import numpy as np
from skimage import data
from skimage.metrics import mean_squared_error, structural_similarity

DATASET = {
    "astronaut": data.astronaut,
    "retina": data.retina,
    "colorwheel": data.colorwheel,
}
GAUSSIAN_STDDEV = 4.0
DEFAULT_SEED = 777



@dataclass
class Sample:
    name: str
    clean: np.ndarray
    noise: np.ndarray
    noisy: np.ndarray

def load_rgb(path):
    encoded = path.read_bytes()
    if not encoded:
        raise ValueError(f"Файл изображения пуст: {path}")
    image = cv2.imdecode(np.frombuffer(encoded, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Не удалось прочитать изображение: {path}")
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

def generate_samples(images=None, *, stddev=GAUSSIAN_STDDEV, seed=DEFAULT_SEED):
    if not np.isfinite(stddev) or stddev <= 0:
        raise ValueError("Стандартное отклонение шума должно быть положительным и конечным")
    rng = np.random.default_rng(seed)
    if images is None:
        images = ((name, load()) for name, load in DATASET.items())
    for name, rgb in images:
        if min(rgb.shape[:2]) < 3:
            raise ValueError(f"Высота и ширина изображения {name} должны быть не меньше 3 пикселей")
        clean = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        noise = rng.normal(0, stddev, clean.shape).astype(np.float32)
        noisy = cv2.add(clean, noise, dtype=cv2.CV_8U)
        yield Sample(name, clean, noise, noisy)

def denoise(image, *, stddev=GAUSSIAN_STDDEV):
    return {
        "Усреднение 3 x 3": cv2.blur(image, (3, 3)),
        "Медианный 3 x 3": cv2.medianBlur(image, 3),
        "Гауссов 5 x 5": cv2.GaussianBlur(image, (5, 5), sigmaX=0.8),
        "Нелокальное усреднение": cv2.fastNlMeansDenoising(image, h=stddev),
    }

def measure_quality(reference, image):
    window_size = min(7, *reference.shape)
    if window_size % 2 == 0:
        window_size -= 1
    mse = mean_squared_error(reference, image)
    ssim = structural_similarity(reference, image, data_range=255, win_size=window_size)
    return mse, ssim

def quality_panel(label, reference, image):
    mse, ssim = measure_quality(reference, image)
    print(f"  {label}: MSE = {mse:.4f}, SSIM = {ssim:.6f}")
    return f"{label}\nSSIM = {ssim:.4f}", image

def geometric_mean_filter(image):
    windows = np.lib.stride_tricks.sliding_window_view(image, (3, 3))
    products = windows.prod(axis=(-2, -1), dtype=np.float64)
    filtered = image.copy()
    # Каждое среднее записывается в центральный пиксель окна 3 × 3.
    filtered[1:-1, 1:-1] = np.rint(products ** (1 / 9)).astype(np.uint8)
    return filtered

def notebook_examples(sample, seed):
    clean = sample.clean
    random_values = np.random.default_rng(seed).integers(0, 101, size=clean.shape)
    pepper = random_values == 0
    salt = random_values == 100
    mask = np.full_like(clean, 128)
    mask[pepper] = 0
    mask[salt] = 255
    impulse = clean.copy()
    impulse[pepper] = 0
    impulse[salt] = 255

    kernel_5 = np.ones((5, 5), dtype=np.float32) / 25
    averaged = cv2.filter2D(clean, -1, kernel_5)
    blurred = cv2.blur(clean, (5, 5))
    laplacian = np.array([[0, -10, 0], [-10, 40, -10], [0, -10, 0]], dtype=np.float32)

    print(f"\nДополнительные примеры({sample.name})")
    return [
        [
            ("Гауссов шум", sample.noise),
            ("Маска «соль и перец»", mask),
            quality_panel("Соль и перец", clean, impulse),
            quality_panel("Соль и перец после медианы", clean, cv2.medianBlur(impulse, 3)),
            quality_panel("Билатеральный", clean, cv2.bilateralFilter(sample.noisy, 9, 75, 75)),
            quality_panel("Среднее геометрическое", clean, geometric_mean_filter(sample.noisy)),
        ],
        [
            ("Усреднение через filter2D", averaged),
            quality_panel("Усреднение через blur", averaged, blurred),
            ("Лапласиан", cv2.filter2D(clean, -1, laplacian)),
        ],
    ]

def plot_results(rows, stddev, output):
    columns = max(map(len, rows))
    figure, axes = plt.subplots(
        len(rows), columns, figsize=(3 * columns, 3 * len(rows)),
        layout="constrained", squeeze=False,
    )
    for axis in axes.flat:
        axis.set_axis_off()
    for row_axes, panels in zip(axes, rows):
        for axis, (label, image) in zip(row_axes, panels):
            vmin, vmax = (-3 * stddev, 3 * stddev) if image.dtype == np.float32 else (0, 255)
            axis.imshow(image, cmap="gray", vmin=vmin, vmax=vmax)
            axis.set_title(label)
    if output is None:
        plt.show()
    else:
        figure.savefig(output, dpi=150)
    plt.close(figure)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", nargs="?", type=Path,
                        help="Путь к изображению (по умолчанию выборка из skimage.data)")
    parser.add_argument("--stddev", type=float, default=GAUSSIAN_STDDEV,
                        help=f"Стандартное отклонение гауссова шума (по умолчанию {GAUSSIAN_STDDEV})")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help=f"Начальное состояние генератора (по умолчанию {DEFAULT_SEED})")
    parser.add_argument("--output", type=Path, help="Сохранить сравнение изображений в файл")
    parser.add_argument("--notebook-extras", action="store_true",
                        help="Показать дополнительные примеры ноутбука на первом изображении")
    args = parser.parse_args()

    try:
        images = [(args.image.name, load_rgb(args.image))] if args.image else None
        samples = list(generate_samples(images, stddev=args.stddev, seed=args.seed))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(f"Гауссов шум: σ = {args.stddev:g}, seed = {args.seed}")
    rows = []
    for sample in samples:
        print(f"\n{sample.name}")
        results = {"С гауссовым шумом": sample.noisy, **denoise(sample.noisy, stddev=args.stddev)}
        rows.append([
            (f"{sample.name}\nОригинал", sample.clean),
            *(quality_panel(label, sample.clean, image) for label, image in results.items()),
        ])
    if args.notebook_extras:
        rows.extend(notebook_examples(samples[0], args.seed))
    plot_results(rows, args.stddev, args.output)


if __name__ == "__main__":
    main()
