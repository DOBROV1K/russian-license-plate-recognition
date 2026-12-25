"""Подготовка фотографии к распознаванию. Лабораторные 2, 3 и 5."""

from PIL import Image


def grayscale(photo):
    """У каждого пикселя вместо трёх цветов остаётся одна яркость."""
    # В режиме L пиксель хранит число от 0 (чёрный) до 255 (белый).
    gray = Image.new("L", photo.size)
    source = photo.convert("RGB")
    # load() даёт доступ к пикселям по координатам [x, y].
    # Начало координат в левом верхнем углу. Вниз растёт y, вправо — x.
    rgb = source.load()
    pixels = gray.load()
    for y in range(photo.height):
        for x in range(photo.width):
            r, g, b = rgb[x, y]
            # Например, для (60, 90, 120) получим 90. Знак // отбрасывает дробь.
            pixels[x, y] = (r + g + b) // 3
    return gray


def median_filter(gray):
    """Окно 3×3. Края оставляем без изменений."""
    # Читаем из gray, записываем в копию. Иначе уже обработанные точки
    # изменят значения в соседнем окне и результат будет зависеть от порядка обхода.
    result = gray.copy()
    source = gray.load()
    pixels = result.load()
    for y in range(1, gray.height - 1):
        for x in range(1, gray.width - 1):
            # Включаем центральную точку и восемь соседей.
            # range(x - 1, x + 2) даёт три координаты — x - 1, x, x + 1.
            window = []
            for j in range(y - 1, y + 2):
                for i in range(x - 1, x + 2):
                    window.append(source[i, j])
            window.sort()
            # Одиночная чёрная точка на светлом фоне попадёт в начало списка.
            # В середине останется яркость, характерная для фона.
            pixels[x, y] = window[4]  # Пятый элемент из девяти — медиана.
    return result


def automatic_threshold(gray):
    """Метод последовательных приближений. Гистограмму строим один раз."""
    # В режиме L каждый байт — яркость одного пикселя.
    # Например, histogram[80] покажет, сколько пикселей имеют яркость 80.
    histogram = [0] * 256
    for brightness in gray.tobytes():
        histogram[brightness] += 1

    levels = [i for i in range(256) if histogram[i] > 0]
    if len(levels) == 1:
        # Если все точки одинаковы, разделить их на две группы невозможно.
        # Выходим до деления на число точек в пустой группе.
        return 128
    # Начинаем с середины между самой тёмной и самой светлой точками.
    # При нечётной сумме +1 перед делением округляет середину вверх.
    threshold = (levels[0] + levels[-1] + 1) // 2
    while True:
        dark_sum = light_sum = 0
        dark_count = light_count = 0
        # Обходим всего 256 значений гистограммы при каждой попытке.
        # Если яркость 30 встретилась 10 раз, её вклад в сумму равен 30 * 10.
        for value, count in enumerate(histogram):
            if value < threshold:
                dark_sum += value * count
                dark_count += count
            else:
                light_sum += value * count
                light_count += count

        dark_mean = dark_sum / dark_count
        light_mean = light_sum / light_count
        # Например, средние яркости 42 и 170 дают новый порог 106.
        new_threshold = round((dark_mean + light_mean) / 2)
        if abs(new_threshold - threshold) <= 1:
            # Граница почти перестала меняться. Используем текущий порог.
            return threshold
        # С новой границей часть пикселей перейдёт из одной группы в другую.
        threshold = new_threshold


def binarize(gray, threshold):
    """Чёрные символы (0) на белом фоне (255)."""
    result = Image.new("L", gray.size)
    # При пороге 106 яркость 105 станет чёрной, а 106 уже белой.
    # putdata записывает полученные значения в том же порядке, строка за строкой.
    result.putdata([0 if value < threshold else 255 for value in gray.tobytes()])
    return result
