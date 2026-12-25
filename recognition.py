"""Сравнение с эталонами. Результат всегда записываем кириллицей."""

from pathlib import Path

from PIL import Image

from processing import automatic_threshold, binarize, grayscale, median_filter
from segmentation import find_symbols


LETTERS = "АВЕКМНОРСТУХ"
DIGITS = "0123456789"
# Ищем папку рядом с этим файлом, даже если запустили программу из другой папки.
TEMPLATES = Path(__file__).parent / "templates"


def normalize(symbol):
    """Растягиваем вырезанный символ на сетку 32×48 методом ближайшего соседа."""
    # Все символы и эталоны должны иметь одинаковое число строк и столбцов,
    # чтобы мы могли сравнить точки на одних и тех же местах.
    result = Image.new("L", (32, 48))
    pixels = result.load()
    source = symbol.load()
    for y in range(48):
        for x in range(32):
            # Идём от новой картинки к исходной. Прибавляем 0.5, чтобы
            # взять центр нового пикселя. int даёт индекс в исходной картинке.
            old_x = int((x + 0.5) * symbol.width / 32)
            old_y = int((y + 0.5) * symbol.height / 48)
            # Копируем цвет целиком, поэтому новых оттенков серого не возникает.
            pixels[x, y] = source[old_x, old_y]
    return result


def load_templates():
    # Ключ словаря — символ, значение — список его образцов.
    # Например, templates["9"] содержит две картинки одной цифры.
    templates = {}
    for char in LETTERS + DIGITS:
        templates[char] = []
        # Например, у девятки два начертания с разными хвостиками — 9.png и 9b.png.
        files = [TEMPLATES / f"{char}.png"]
        extra = TEMPLATES / f"{char}b.png"
        if extra.exists():
            files.append(extra)
        for path in files:
            with Image.open(path) as image:
                # У эталонов уже есть белый фон и тёмные штрихи.
                # Применяем постоянный порог 128 и приводим к размеру 32×48.
                templates[char].append(normalize(binarize(image.convert("L"), 128)))
    return templates


def compare(symbol, template):
    """Доля одинаковых пикселей в двух чёрно-белых картинках."""
    matches = 0
    # zip берёт по одной точке с одинаковой позицией из двух изображений.
    # Совпадением считаем и два чёрных пикселя, и два белых.
    for a, b in zip(symbol.tobytes(), template.tobytes()):
        if a == b:
            matches += 1
    return 100 * matches / (32 * 48)  # 1345 совпадений из 1536 дают примерно 87,6%.


def recognize_symbol(symbol, alphabet, templates):
    # В alphabet передаём только допустимые на этом месте буквы или цифры.
    # Проценты лежат в пределах 0–100, поэтому первый результат всегда выше -1.
    best_char = ""
    best_score = -1
    for char in alphabet:
        for template in templates[char]:
            score = compare(symbol, template)
            # Запоминаем символ и оценку лучшего из всех просмотренных образцов.
            if score > best_score:
                best_score = score
                best_char = char
    return best_char, best_score


def segment(gray, threshold):
    """Разделяем символы. Вручную заданный порог не меняем."""
    # None приходит из окна, если стоит галочка «Авто».
    auto = threshold is None
    if auto:
        threshold = automatic_threshold(gray)
    binary = binarize(gray, threshold)
    # В main и region пока только координаты прямоугольников.
    # Какие именно знаки внутри, выясним позже, при сравнении с эталонами.
    main, region = find_symbols(binary)
    if not auto or (len(main) == 6 and len(region) in (2, 3)):
        return threshold, binary, main, region

    # Мелкие цифры могут слиться с рамкой, а тонкие линии — разорваться.
    # Если количество знаков неверное, пробуем соседние пороги.
    # Меньший порог оставляет меньше чёрных точек, больший — больше.
    for offset in (-10, 10, -20, 20):
        value = threshold + offset
        if not 1 <= value <= 255:
            continue
        candidate = binarize(gray, value)
        left, right = find_symbols(candidate)
        if len(left) == 6 and len(right) in (2, 3):
            return value, candidate, left, right
    # Если все попытки неудачны, покажем исходный вариант и найденные рамки.
    return threshold, binary, main, region


def recognize(photo, templates, threshold=None, use_filter=True):
    """Весь алгоритм по шагам. Сохраняем этапы для показа в окне."""
    # 1. Проверяем форму выделения. Ожидаем вытянутую однострочную табличку.
    if not 3 <= photo.width / photo.height <= 7:
        raise ValueError("Обведите мышью весь номер по краям таблички, включая регион.")
    # Ширину фиксируем, высоту пересчитываем с сохранением пропорций.
    height = round(520 * photo.height / photo.width)
    photo = photo.resize((520, height), Image.Resampling.BICUBIC)

    # 2. Оставляем только яркость. По желанию убираем мелкий шум.
    gray = grayscale(photo)
    filtered = median_filter(gray) if use_filter else gray

    # 3. Получаем чёрно-белое изображение и рамки в порядке чтения.
    threshold, binary, main, region = segment(filtered, threshold)
    boxes = main + region

    # Этот словарь вернётся в App.run(). Даже при ошибке в нём останутся
    # промежуточные картинки, чтобы можно было увидеть причину.
    result = {
        "gray": gray, "filtered": filtered, "binary": binary,
        "threshold": threshold, "boxes": boxes, "symbols": [], "text": "",
        "error": "",
    }

    # 4. Если пропустить хотя бы одну букву, позиции остальных знаков
    # могут сместиться. Проверяем количество рамок до распознавания.
    if len(main) != 6 or len(region) not in (2, 3):
        result["error"] = (
            f"Слева найдено {len(main)} из 6 знаков, в регионе — {len(region)} из 2–3. "
            "Уточните выделение или измените порог."
        )
        return result

    # 5. Вырезаем по одному символу, приводим к размеру эталона и сравниваем.
    # enumerate даёт и порядковый номер, и сам прямоугольник.
    for position, box in enumerate(boxes):
        symbol = normalize(binary.crop(box))
        # Позиции    0 1 2 3 4 5 | 6 7
        # Символы    С 0 8 6 С С | 6 1
        # Так в позиции 1 ноль сравнивается только с цифрами, без буквы О.
        alphabet = LETTERS if position in (0, 4, 5) else DIGITS
        char, score = recognize_symbol(symbol, alphabet, templates)
        # Отдельно храним данные для карточек в окне и итоговую строку.
        # Сложение строк сохраняет начальные нули, например в регионе 02.
        result["symbols"].append((symbol, char, score))
        result["text"] += char
    return result
