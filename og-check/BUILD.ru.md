# Как воспроизвести TEST 3 на компьютере

[English](BUILD.md) · [Инструкция и разбор отчёта](README.ru.md) · [Сценарий сборки](run_lab.py) · [ARM-тесты](bench.py) · [Эталонные данные](evidence.json)

Для быстрой проверки 17 отчётов достаточно `py -3.12 og-check/verify.py` на Windows или `python3.12 og-check/verify.py` на macOS. Ниже описана отдельная проверка со сборкой. Весь цикл с ARM-кодом выполнен на Windows. В CI на трёх ОС для OG CHECK проверяются сохранённые отчёты и исходник. Полный цикл на Mac ещё не подтверждён.

## 1. Собрать и сверить приложение

Откройте терминал в корне проекта. Понадобятся Git, Python 3.12 и компилятор [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) для `arm-none-eabi` в PATH. Проверьте командой `arm-none-eabi-gcc --version`. Для совпадения хешей используйте ту же сборку xPack 15.2.1-1.1. Другая версия может дать другие байты. Папка SDK для TEST 3 отличается от SDK [стенда R23](../BUILD.ru.md). Повторно клонировать её не нужно.

**Windows PowerShell**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
git clone --depth 1 --branch v0.8.2 https://github.com/WonderLantern/wonder-lantern-z30.git private/wl-082
.\.venv\Scripts\python.exe og-check/run_lab.py
```

**macOS Terminal**
```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lab.txt
git clone --depth 1 --branch v0.8.2 https://github.com/WonderLantern/wonder-lantern-z30.git private/wl-082
.venv/bin/python og-check/run_lab.py
```

[Сборщик](run_lab.py) проверяет чистоту SDK и точный коммит, собирает [ogcheck.c](ogcheck.c) и проверяет идентификатор, SHA-256 и отсутствие перехватчиков. Ожидается `PASS OG CHECK 1.1 exact build, no hooks`. Файлы Nikon для этого шага не нужны.

## 2. Повторить запуск ARM-кода

Положите свой [оригинал Nikon Z30 C1.20](https://downloadcenter.nikonimglib.com/en/download/fw/556.html) в `private/Z_30_0120.bin`. Входной файл проверяется по SHA-256. Данные Z50 не требуются.

**Windows**
```powershell
.\.venv\Scripts\python.exe og-check/run_lab.py --stock private/Z_30_0120.bin
```

**macOS**
```sh
.venv/bin/python og-check/run_lab.py --stock private/Z_30_0120.bin
```

Временная сборка сверяет загрузчик, ядро, модули, список и тестовый рисунок с хешами TEST 3. Название TEST 1 внутри базовой сборки сохранено для побайтного совпадения. В сценарии `full` загружаются все пять модулей, в остальных только OG CHECK. Фото-LUT исключены из эмуляции. Каждый запуск получает отдельную виртуальную карту в памяти. Все 17 результатов должны совпасть побайтно. В конце появится `PASS 17 simulated ARM runs matched. No device tested.` Временные файлы удаляются. Сценарий не создаёт комплект для SD.

## Какие случаи проверяются

| Сценарии | Ожидаемый результат в модели |
|---|---|
| drive, bank, buffers, full | Выбор отдельных тестов исключает чтение остальных полей. В full доступны пять страниц модулей. |
| clean, previous | Работа без старого файла и переход от сеанса 3 к 4. Посторонняя настройка сохраняется при её наличии. |
| stock, model | Заданы нулевой Bank 3 и 60 либо маркеры модели и 40. Это входные условия опыта. |
| missing, odd | При смене нуля на другой класс опрос продолжается. Необычные значения и счётчик выше 254 помечаются. |
| mixed | Сохраняются отметки 40 и 60 без порядка. |
| no-ring, manual, idle | Ручное завершение без кольца и с кольцом, автоматическое завершение по тайм-ауту. |
| first-fail, second-fail, cancel | Остаётся только итог, только начало или начальная запись после отмены. |

[Отдельные тесты анализатора](verify.py) проверяют повреждение каждой из двух контрольных сумм, обрыв файла, неверный заголовок, смешанные режимы и номера сеансов. При расхождении сохраните имя сценария и вывод команды без личных путей. Не заменяйте эталонные данные ради прохождения проверки.
