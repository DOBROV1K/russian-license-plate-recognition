"""Запуск программы и графический интерфейс. Алгоритмы — в recognition.py."""

import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, ImageTk

from recognition import load_templates, recognize


FOLDER = Path(__file__).parent  # Папка, в которой лежит main.py.
# Цвета окна в формате RGB. Одни и те же значения используем в разных блоках.
NAVY = "#142941"
BLUE = "#1859ce"
GRAY = "#52667e"
LIGHT = "#edf2f8"
WHITE = "#ffffff"


# Эти две функции задают общий вид надписей и кнопок.
# parent — окно или блок, внутри которого появится элемент.
def label(parent, text, size=10, color=NAVY, bold=False):
    font = ("Segoe UI", size, "bold" if bold else "normal")
    return tk.Label(parent, text=text, font=font, fg=color, bg=parent["bg"])


def button(parent, text, action, bg=LIGHT, fg=BLUE):
    # Передаём саму функцию в command. Tkinter вызовет её при нажатии.
    return tk.Button(parent, text=text, command=action, bg=bg, fg=fg,
                     font=("Segoe UI", 10, "bold"), relief="flat", bd=0,
                     padx=14, pady=6, cursor="hand2", activebackground="#d7e7ff")


def show_image(widget, image, width, height):
    """Подгоняем картинку под окно без искажения пропорций."""
    preview = ImageOps.contain(image, (width, height), Image.Resampling.LANCZOS)
    widget.image = ImageTk.PhotoImage(preview)  # Сохраняем ссылку для Tkinter.
    widget.configure(image=widget.image, text="")


class App:
    def __init__(self, root):
        # __init__ выполняется при создании окна приложения.
        # Через self разные методы получают доступ к одним и тем же данным.
        self.root = root
        self.templates = load_templates()  # Читаем образцы один раз при запуске.
        # Эти переменные связаны с галочками и ползунком.
        # get() читает значение, set() меняет его и обновляет элемент окна.
        self.auto = tk.BooleanVar(value=True)
        self.median = tk.BooleanVar(value=True)
        self.threshold = tk.IntVar(value=128)
        self.start = None  # Здесь будут координаты начала выделения.
        self.examples = sorted(path for path in (FOLDER / "images").glob("*")
                               if path.suffix.lower() in (".png", ".jpg", ".jpeg"))
        self.example_index = 0

        root.title("Распознавание автомобильных номеров")
        root.configure(bg=LIGHT)
        root.resizable(False, False)
        self.build_window()
        self.next_example()

    def build_window(self):
        # Frame объединяет элементы в блок. Внутри блока pack размещает
        # элементы у выбранной стороны, а grid в body задаёт строки и столбцы.
        top = tk.Frame(self.root, bg=NAVY, padx=20, pady=13)
        top.pack(fill="x")
        label(top, "Распознавание номеров", 16, WHITE, True).pack(side="left")
        button(top, "Открыть фото", self.open_photo, BLUE, WHITE).pack(side="right")
        button(top, "Другой пример", self.next_example, "#284462", WHITE).pack(side="right", padx=10)

        body = tk.Frame(self.root, bg=LIGHT)
        body.pack(padx=18, pady=14)
        left = tk.Frame(body, bg=WHITE, padx=14, pady=10)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        right = tk.Frame(body, bg=WHITE, padx=14, pady=10)
        right.grid(row=0, column=1, sticky="nsew")

        title = tk.Frame(left, bg=WHITE)
        title.pack(fill="x")
        label(title, "01   Исходное фото", 11, bold=True).pack(side="left")
        button(title, "Сбросить выделение", self.reset).pack(side="right")
        self.canvas = tk.Canvas(left, width=464, height=256, bg=LIGHT,
                                highlightthickness=0, cursor="crosshair")
        self.canvas.pack(pady=8)
        # Три события мыши по порядку — нажатие, движение, отпускание.
        # Tkinter передаёт координаты мыши в аргументе event каждого метода.
        self.canvas.bind("<Button-1>", self.begin_selection)
        self.canvas.bind("<B1-Motion>", self.draw_selection)
        self.canvas.bind("<ButtonRelease-1>", self.end_selection)
        label(left, "Обведите табличку целиком, включая код региона.", 10, GRAY).pack(anchor="w")

        # Справа показываем две стадии обработки одного выделения.
        options = tk.Frame(right, bg=WHITE)
        options.pack(fill="x")
        self.stage = label(options, "02   Оттенки серого", 11, bold=True)
        self.stage.pack(side="left")
        tk.Checkbutton(options, text="Медиана 3×3", variable=self.median,
                       command=self.run, bg=WHITE, fg=GRAY, font=("Segoe UI", 10)).pack(side="right")
        self.gray = tk.Label(right, bg=LIGHT, bd=0)
        self.gray.pack(pady=6, fill="both", expand=True)
        label(right, "03   Бинаризация и границы символов", 11, bold=True).pack(anchor="w")
        self.binary = tk.Label(right, bg=LIGHT, bd=0)
        self.binary.pack(pady=6, fill="both", expand=True)

        controls = tk.Frame(right, bg=WHITE, width=464, height=38)
        controls.pack()
        controls.pack_propagate(False)
        label(controls, "Порог").pack(side="left")
        tk.Label(controls, textvariable=self.threshold, width=4, bg=WHITE,
                 fg=BLUE, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.slider = tk.Scale(controls, from_=1, to=255, orient="horizontal",
                               variable=self.threshold, showvalue=False, bg=WHITE,
                               highlightthickness=0, bd=0, troughcolor=LIGHT)
        self.slider.pack(side="left", fill="x", expand=True)
        # Запускаем расчёт после отпускания, чтобы не обрабатывать фото
        # заново при каждом смещении ползунка на один пиксель.
        self.slider.bind("<ButtonRelease-1>", self.update_threshold)
        self.slider.bind("<KeyRelease>", self.update_threshold)
        tk.Checkbutton(controls, text="Авто", variable=self.auto, command=self.run,
                       bg=WHITE, fg=GRAY, font=("Segoe UI", 10)).pack(side="left")
        button(controls, "Распознать", self.run, BLUE, WHITE).pack(side="right")

        # Внизу слева будет весь номер, справа — карточки отдельных знаков.
        bottom = tk.Frame(body, bg=WHITE, padx=16, pady=12)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        summary = tk.Frame(bottom, bg=WHITE)
        summary.pack(side="left", anchor="n")
        label(summary, "04   Результат", 11, bold=True).pack(anchor="w")
        self.number = label(summary, "", 23, BLUE, True)
        self.number.pack(anchor="w", pady=5)
        self.details = label(summary, "", 10, GRAY)
        self.details.pack(anchor="w")
        self.cards = tk.Frame(bottom, bg=WHITE, height=111)
        self.cards.pack(side="right")
        self.status = label(body, "", 10, GRAY)
        self.status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

    def next_example(self):
        if not self.examples:
            self.status.config(text="В папке images нет примеров. Откройте своё фото.")
            return
        self.load_photo(self.examples[self.example_index])
        # Остаток от деления (%) возвращает индекс к нулю после последнего фото.
        self.example_index = (self.example_index + 1) % len(self.examples)

    def open_photo(self):
        path = filedialog.askopenfilename(filetypes=[
            ("Изображения", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff"),
            ("Все файлы", "*.*")
        ])
        if path:
            self.load_photo(path)

    def load_photo(self, path):
        try:
            with Image.open(path) as image:
                # Учитываем поворот, записанный камерой в свойствах снимка.
                self.photo = ImageOps.exif_transpose(image).convert("RGB")
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            messagebox.showerror("Не удалось открыть фото", str(error))
            return

        # self.preview нужна для показа. В self.photo сохраняем исходное
        # разрешение, чтобы при выделении маленького номера не потерять детали.
        preview = ImageOps.contain(self.photo, (464, 256))
        self.preview = ImageTk.PhotoImage(preview)
        # Отступы нужны, потому что картинка находится по центру холста.
        self.dx = (464 - preview.width) // 2
        self.dy = (256 - preview.height) // 2
        self.canvas.delete("all")
        self.canvas.create_image(self.dx, self.dy, image=self.preview, anchor="nw")
        self.auto.set(True)
        self.reset()

    def reset(self):
        self.canvas.delete("selection")
        if not hasattr(self, "photo"):
            return
        # До выделения проверяем всё фото. Так можно сразу открыть снимок
        # одной таблички. На общем плане программа попросит обвести номер.
        self.crop = self.photo
        self.run()

    def begin_selection(self, event):
        self.start = (event.x, event.y)

    def draw_selection(self, event):
        # Удаляем только старую рамку. Звёздочка перед self.start передаёт
        # координаты начальной точки как два отдельных аргумента.
        self.canvas.delete("selection")
        self.canvas.create_rectangle(*self.start, event.x, event.y,
                                     outline=BLUE, width=2, tags="selection")

    def end_selection(self, event):
        if not hasattr(self, "photo"):
            return
        # Сортируем координаты, чтобы можно было начать с любого угла.
        x1, x2 = sorted([self.start[0], event.x])
        y1, y2 = sorted([self.start[1], event.y])
        # Пересчёт координат из окна в исходное фото (лабораторная №1).
        # Например, если фото шире копии в 4 раза, то sx равен 4.
        sx = self.photo.width / self.preview.width()
        sy = self.photo.height / self.preview.height()
        # Вычитаем отступы, умножаем на масштаб и ограничиваем края рамки
        # размерами фото на случай, если мышь ушла на пустое поле.
        left = max(0, round((x1 - self.dx) * sx))
        top = max(0, round((y1 - self.dy) * sy))
        right = min(self.photo.width, round((x2 - self.dx) * sx))
        bottom = min(self.photo.height, round((y2 - self.dy) * sy))
        if right - left < 40 or bottom - top < 10:
            self.reset()
            self.status.config(text="Выделение слишком маленькое. Обведите всю табличку.")
            return
        self.draw_selection(event)
        # Вырезаем из оригинала. При повторном выделении он останется целым.
        self.crop = self.photo.crop((left, top, right, bottom))
        self.run()

    def update_threshold(self, event):
        if not self.auto.get():
            self.run()

    def run(self):
        """Распознаём выделенную часть фотографии и обновляем все этапы."""
        if not hasattr(self, "crop"):
            return
        self.slider.config(state="disabled" if self.auto.get() else "normal")
        # Очищаем предыдущий результат, чтобы он не остался при новой ошибке.
        for card in self.cards.winfo_children():
            card.destroy()
        self.number.config(text="—")
        self.details.config(text="")
        self.gray.config(image="", text="Выделите номер на фото")
        self.binary.config(image="", text="Здесь появятся границы символов")
        self.stage.config(text="02   После фильтра" if self.median.get() else "02   Оттенки серого")
        # None означает автоматический расчёт, число — ручную настройку.
        threshold = None if self.auto.get() else self.threshold.get()
        try:
            # Здесь окно передаёт управление алгоритму из recognition.py.
            # Обратно получаем словарь с картинками, координатами и текстом.
            result = recognize(self.crop, self.templates, threshold, self.median.get())
        except ValueError as error:
            self.status.config(text=str(error))
            return

        self.threshold.set(result["threshold"])
        show_image(self.gray, result["filtered"], 460, 103)
        # Рамки рисуем на цветной копии. Синие линии не участвуют в сравнении.
        marked = result["binary"].convert("RGB")
        draw = ImageDraw.Draw(marked)
        for left, top, right, bottom in result["boxes"]:
            draw.rectangle((left - 1, top - 1, right, bottom), outline=BLUE, width=2)
        show_image(self.binary, marked, 460, 103)
        if result["error"]:
            self.status.config(text=result["error"])
            return

        text = result["text"]
        self.number.config(text=text)
        # Срез [:6] даёт первые шесть знаков, [6:] — все оставшиеся цифры.
        self.details.config(text=f"Номер   {text[:6]}      Регион   {text[6:]}")
        for i, (image, char, score) in enumerate(result["symbols"]):
            # Оставляем промежуток перед кодом региона.
            card = tk.Frame(self.cards, bg=LIGHT, padx=10, pady=5)
            card.pack(side="left", padx=(17 if i == 6 else 4, 0))
            picture = tk.Label(card, bd=0)
            picture.pack()
            show_image(picture, image, 32, 48)
            label(card, char, 11, NAVY, True).pack()
            # 75% — граница для подсветки. На выбор символа она не влияет.
            color = "#a14d00" if score < 75 else GRAY
            label(card, f"{score:.0f}%", 9, color).pack()
        hint = "Проценты показывают долю совпавших пикселей символа и эталона."
        if any(score < 75 for image, char, score in result["symbols"]):
            hint += " Проверьте символы, отмеченные оранжевым."
        self.status.config(text=hint)


if __name__ == "__main__":
    # Старт программы при запуске main.py. При импорте окно не открывается.
    window = tk.Tk()
    App(window)
    # Tkinter ждёт действий пользователя и вызывает привязанные к ним методы.
    window.mainloop()
