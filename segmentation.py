"""Выделяем буквы и цифры на чёрно-белой фотографии номера."""


def find_component(pixels, width, height, x, y):
    """Обходим все связанные чёрные пиксели и находим границы символа."""
    # Пока нашли только одну точку. Все четыре границы проходят через неё.
    left = right = x
    top = bottom = y
    # Стек — список точек, у которых ещё нужно проверить соседей.
    # append добавляет точку в конец, pop забирает последнюю добавленную.
    stack = [(x, y)]
    pixels[x, y] = 255  # Отмечаем стартовую точку на рабочей копии.

    while stack:
        x, y = stack.pop()
        # Расширяем прямоугольник, если точка вышла за его текущие границы.
        left = min(left, x)
        right = max(right, x)
        top = min(top, y)
        bottom = max(bottom, y)

        # Четыре соседа, как в лабораторной №2. Диагонали не проверяем.
        for i, j in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]:
            # Сначала проверяем границы картинки, затем читаем цвет соседа.
            if 0 <= i < width and 0 <= j < height and pixels[i, j] == 0:
                stack.append((i, j))
                # Сразу отмечаем точку, чтобы два соседа не добавили её дважды.
                pixels[i, j] = 255

    # В Pillow правая и нижняя границы при вырезании не включаются.
    return left, top, right + 1, bottom + 1


def find_symbols(binary):
    """Ожидаем шесть знаков слева и две или три цифры региона справа."""
    # Во время обхода стираем найденные фигуры. Оригинал понадобится
    # для вырезания символов и сравнения с эталонами.
    work = binary.copy()
    pixels = work.load()
    width, height = work.size
    candidates = []

    for y in range(height):
        for x in range(width):
            if pixels[x, y] != 0:
                continue
            # Чёрная точка начинает новую фигуру. Это может быть буква,
            # цифра, винт или даже вся внешняя рамка.
            box = find_component(pixels, width, height, x, y)
            left, top, right, bottom = box
            w = right - left
            h = bottom - top
            if left < 0.03 * width:
                continue  # Левый край рамки и крепление.

            # Эти границы подобраны по примерам. Доли ширины и высоты
            # позволяют применять одни правила к снимкам разного размера.
            # Слишком узкая фигура может быть перегородкой, широкая — рамкой.
            if not (0.018 * width <= w <= 0.14 * width and w <= 1.3 * h):
                continue
            if 0.18 * height <= h <= 0.95 * height:
                candidates.append(box)

    if not candidates:
        return [], []

    # Три крупные цифры основного номера обычно выше остальных знаков.
    # Берём вторую по величине высоту, чтобы один высокий фрагмент рамки
    # не исказил оценку. Для высот [80, 67, 66, 51] ориентиром будет 67.
    heights = sorted([bottom - top for _, top, _, bottom in candidates], reverse=True)
    digit_height = heights[1] if len(heights) >= 2 else heights[0]

    main = []
    region = []
    # Сортируем по левой границе. В формате А123ВС первые шесть знаков
    # образуют основную часть, затем идут две или три цифры региона.
    for box in sorted(candidates):
        left, top, right, bottom = box
        h = bottom - top
        # Буквы обычно ниже цифр. Например, буква высотой 51 пиксель
        # при ориентире 67 проходит проверку, даже если виден бампер.
        if not 0.55 * digit_height <= h <= 1.35 * digit_height:
            continue  # Винты, надпись RUS, флаг или фрагмент рамки.

        center = (left + right) / 2
        # Диапазоны 66–77% ширины пересекаются из-за возможных полей.
        # Пока слева нет шести знаков, приоритет у основной части.
        # Цифры региона начинаются в верхней половине, над надписью RUS.
        if len(main) < 6 and center < 0.77 * width:
            main.append(box)
        elif center > 0.66 * width and top < 0.5 * height:
            region.append(box)

    return main, region
