"""Проверка алгоритма без запуска окна. Команда для запуска — python -m unittest."""

import unittest
from pathlib import Path

from PIL import Image

from recognition import load_templates, recognize


IMAGES = Path(__file__).parent / "images"


class PlateTests(unittest.TestCase):
    def setUp(self):
        # unittest автоматически вызывает этот метод перед каждым тестом.
        self.templates = load_templates()

    def test_examples(self):
        # subTest укажет имя проблемного примера и позволит проверить остальные.
        for name in ["А213ВО72.png", "К005УР02.jpg", "М804СТ197.jpg", "Н967ЕХ154.jpg"]:
            with self.subTest(name=name), Image.open(IMAGES / name) as photo:
                result = recognize(photo, self.templates)
                # stem убирает расширение. Имя файла используется только для
                # проверки ответа, сама функция recognize получает изображение.
                self.assertEqual(result["text"], Path(name).stem)

    def test_car(self):
        with Image.open(IMAGES / "Фото автомобиля.jpg") as photo:
            # Только в тесте заменяем выделение мышью на заранее известные координаты.
            plate = photo.crop((703, 484, 865, 533))
            result = recognize(plate, self.templates)
            self.assertEqual(result["text"], "Е898КВ55")

    def test_manual_threshold(self):
        with Image.open(IMAGES / "А213ВО72.png") as photo:
            result = recognize(photo, self.templates, threshold=130, use_filter=False)
            self.assertEqual(result["threshold"], 130)
            self.assertEqual(result["text"], "А213ВО72")

    def test_selection_with_margins(self):
        # Если захватить часть бампера, буквы занимают лишь 30% высоты
        # выделения, а первая цифра региона сдвигается влево.
        for name in ["А213ВО72.png", "М804СТ197.jpg"]:
            with self.subTest(name=name), Image.open(IMAGES / name) as plate:
                photo = Image.new("RGB", (1200, 388), "#aaaaaa")
                photo.paste(plate.resize((1040, 224)), (40, 82))
                result = recognize(photo, self.templates, threshold=106)
                self.assertEqual(result["text"], Path(name).stem)

    def test_region_touching_frame(self):
        with Image.open(IMAGES / "А213ВО72.png") as photo:
            # Серая полоса соединяет семёрку с рамкой при высоком пороге.
            photo.paste((125, 125, 125), (840, 0, 854, 48))
            manual = recognize(photo, self.templates, threshold=140)
            self.assertEqual(manual["threshold"], 140)
            self.assertTrue(manual["error"])
            auto = recognize(photo, self.templates)
            self.assertEqual(auto["text"], "А213ВО72")
            self.assertLess(auto["threshold"], 140)

    def test_empty_plate(self):
        # У белого прямоугольника подходящие пропорции, но на нём нет знаков.
        # Ожидаем сообщение об ошибке и пустую строку вместо номера.
        photo = Image.new("RGB", (520, 112), "white")
        result = recognize(photo, self.templates)
        self.assertTrue(result["error"])
        self.assertEqual(result["text"], "")

    def test_whole_car_requires_selection(self):
        with Image.open(IMAGES / "Фото автомобиля.jpg") as photo:
            # Для общего плана ожидаем ValueError. Окно перехватит его
            # в App.run() и покажет подсказку о выделении таблички.
            with self.assertRaises(ValueError):
                recognize(photo, self.templates)
