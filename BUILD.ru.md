# Сборка на Windows и macOS

[На главную](README.ru.md) · [English](BUILD.md)

**Только ПК. Не устанавливать на камеру.** Сначала пройдите короткую инструкцию на главной странице. Все команды ниже выполняются в корне проекта.

## Проверка MOV и кода C

Выберите свою систему. Первая команда создаст локальное окружение Python. Обычный `build.py` компилирует тесты с GCC или Clang и запускает быструю проверку. В тестовую сборку подставляются нулевые сигнатуры и пустые таблицы обработки. В отдельной проверке S112 сравниваются реальные сохранённые измерения Z50.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build.py
.\.venv\Scripts\python.exe lab/bench30/s112.py
.\.venv\Scripts\python.exe verify.py --video
```

### macOS Terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
.venv/bin/python lab/bench30/s112.py
.venv/bin/python verify.py --video
```

Ожидаются 216 декодированных кадров, 16 переходов и 48 отрицательных тестов. Флаг `--r22` у `verify.py` выбирает предыдущую серию. Скрипт читает сохранённые файлы, новый захват не выполняется.

## ARM и диагностика

Установите [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) для своей системы с целью `arm-none-eabi`. Добавьте каталог `bin` в PATH. Команда `arm-none-eabi-gcc --version` должна показать версию. В лаборатории использовался xPack 15.2.1-1.1.

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install unicorn==2.1.4
.\.venv\Scripts\python.exe diagnose.py --full
```

```sh
# macOS
.venv/bin/python -m pip install unicorn==2.1.4
.venv/bin/python diagnose.py --full
```

`--full` компилирует шесть объектов в `.local/arm-objects`, запускает изолированный тест Stock в Unicorn и проверяет MOV. Для проверки своих 17 YF4 добавьте `--luts путь_к_каталогу`, где находятся `Z30/LUT` и `alternate/replace-slot-16`. Флаг `--cmos путь_к_WL-CMOS.BIN` проверяет заголовок, сумму и четыре прямоугольника WLC1 v2. Данные S112 и журнал SNS1 другой структуры.

## Сверка сборки R23 по SHA-256

Необязательно. Нужны Git, Arm GCC и три собственных файла в `private/`. В обычном клоне их нет. Не подставляйте вместо EG209020.BIN контейнер от Nikon. Это конкретный лабораторный вариант preview из R4. Без него остановитесь на тестах выше.

| File | SHA-256 |
|---|---|
| Z_30_0120.bin | `1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a` |
| EG209020.BIN | `7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd` |
| EG1630YA.BIN | `9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139` |

```sh
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
```

```powershell
# Windows
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
.\.venv\Scripts\python.exe rebuild.py private private/sdk
```

```sh
# macOS
.venv/bin/python -m pip install -r requirements-lab.txt
.venv/bin/python rebuild.py private private/sdk
```

Ядро берётся из R22. [Сборщик](rebuild.py) проверяет хеши ядра, модуля R23 и 44 точки подключения по [манифесту](lab/r23/build.json). Временные файлы удаляются. Проверено на Windows. Для этой части на Mac могут понадобиться совместимые сборки Keystone и Arm GCC. Полное создание новых трасс также требует прежнего набора R4, исходных LUT и окружения лаборатории. Исторические `check-*.ps1` ссылаются на исходные журналы, образы и локальные пути.

## Эмулятор

[Поправка](emulator/z30-lab.diff) добавляет варианты embedded и preview в исходник платы и инструмент запуска WonderLantern. Это изменение для QEMU 10.2.4. Видеотесты стендов 29 и 30 используют Unicorn. Сборка QEMU для них не нужна. Проверить применимость патча можно на обеих системах.

```sh
git clone https://github.com/WonderLantern/z30-qemu.git private/qemu
git -C private/qemu checkout --detach e365ac4ed21359c6f9fa4203efd41549cc0c0925
git -C private/qemu apply --check ../../emulator/z30-lab.diff
git -C private/qemu apply ../../emulator/z30-lab.diff
```

Для сборки платы смотрите [инструкцию Linux базового проекта](https://github.com/WonderLantern/z30-qemu/tree/e365ac4ed21359c6f9fa4203efd41549cc0c0925). В архиве нет готового QEMU. Скрипт `lab/build_qemu.py` относится к старому дереву сборки Windows.
