# Сборка на Windows и macOS

[На главную](README.ru.md) · [English](BUILD.md)

**Для OG CHECK 1.1** откройте [сборку TEST 3](og-check/BUILD.ru.md). Она использует Wonder Lantern v0.8.2 в `private/wl-082`. Далее описан стенд R23 с другой версией SDK.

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

## Сборка R23 из двух локальных файлов

**Результат — стенд для ПК. Не устанавливать на камеру.** [Сборщик](build_lab.py) заново создаёт промежуточный образ R4, ядро R22 и пять модулей. Готовый образ R4 искать не нужно. Для [простых тестов](sensor-tests/README.ru.md) можно пропустить этот раздел.

1. Распакуйте [исходники](https://github.com/n510z/z30-open-gate/archive/refs/heads/main.zip) в короткий путь. Откройте терминал в каталоге с `build_lab.py`. Создайте в нём папку `private`.
2. Поместите туда свой [оригинальный файл Nikon Z30 C1.20](https://downloadcenter.nikonimglib.com/en/download/fw/556.html) под именем `Z_30_0120.bin`.
3. По [инструкции Z50 YA](https://github.com/n510z/z50-open-gate/blob/main/README.ru.md) соберите YA на ПК. Скопируйте из результата `SD-card/EG1630YA.BIN` в `private`. Сборщик берёт из YA таблицы предпросмотра и 30p. Обновлять ни одну камеру не требуется. Не подменяйте YA файлом XZ.
4. Установите Git, Python 3.12 и [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) с `arm-none-eabi-gcc` в PATH. Эталонная версия xPack 15.2.1-1.1. Скачайте SDK командами ниже один раз. При повторной сборке пропустите git clone. Рабочее дерево SDK должно быть чистым.

### Windows · PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lab.txt
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
arm-none-eabi-gcc --version
.\.venv\Scripts\python.exe -B build_lab.py --run --save
```

### macOS · Terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-lab.txt
git clone https://github.com/WonderLantern/wonder-lantern-z30.git private/sdk
git -C private/sdk checkout --detach 7f42b91b0904a80b478c8706805500ebcaa93b0f
arm-none-eabi-gcc --version
.venv/bin/python -B build_lab.py --run --save
```

### SHA-256

| File | SHA-256 |
|---|---|
| Z_30_0120.bin | `1a5449ef505f1f347ed4e066a6a3f588ea542240680e83f4ebcae3b16da3434a` |
| EG1630YA.BIN | `9f2e6e8975db9da71ddf1c17e400897c24821709c1e769c7a0ee1841126ba139` |
| EG209020.BIN (intermediate) | `7413ca700b9839d62981030b95fe9e0c29d3cefa6116663b7880c25e1e1da7dd` |

### Что будет на выходе

- Без параметров проверяются сборка, хеши и [44 точки подключения](lab/r23/build.json). `--run` запускает обе очередности профилей и сравнивает результаты с [эталонами](lab/bench30/README-RU.md). `--save` сохраняет отдельный архив `.local/r23-…/R23-PC-ONLY.zip`. В конце программа печатает полный путь. В macOS для отображения скрытых папок нажмите ⌘⇧.
- Внутри находятся файлы модели с расширением .fixture, отчёт, загрузчик, ядро, сетки, Snake, Level, Dendy с собственным тестовым картриджем и Open Gate. Не переименовывайте файлы и не копируйте их на карту. Архив содержит локально созданные производные образы. Не публикуйте его.
- Ожидайте два сообщения `PASS direct control` со статусом 0, 0, 1. Так воспроизводится отказ без третьего банка. Затем для каждого порядка должна пройти проверка `PASS regenerated synthetic boot`. Итог — `PASS R23 PC build`. Настоящие 17 LUT проверяются отдельно через `diagnose.py --luts`. В архив сборщика они не входят.
- Полный прогон подтверждён на Windows. На macOS проверяйте версии Keystone, GCC и кодека. Другой компилятор или кодек может дать другой хеш. Не отключайте проверки. Если нет двух файлов, выполните `verify.py` и `sensor-tests/compare.py`. Это проверит опубликованные результаты.
- Старый [rebuild.py](rebuild.py) оставлен для сверки при наличии готового R4. [Методика сравнения](sensor-tests/README.ru.md) · [Следующие опыты](sensor-tests/NEXT.ru.md).

## Эмулятор

[Поправка](emulator/z30-lab.diff) добавляет варианты embedded и preview в исходник платы и инструмент запуска WonderLantern. Это изменение для QEMU 10.2.4. Видеотесты стендов 29 и 30 используют Unicorn. Сборка QEMU для них не нужна. Проверить применимость патча можно на обеих системах.

```sh
git clone https://github.com/WonderLantern/z30-qemu.git private/qemu
git -C private/qemu checkout --detach e365ac4ed21359c6f9fa4203efd41549cc0c0925
git -C private/qemu apply --check ../../emulator/z30-lab.diff
git -C private/qemu apply ../../emulator/z30-lab.diff
```

Для сборки платы смотрите [инструкцию Linux базового проекта](https://github.com/WonderLantern/z30-qemu/tree/e365ac4ed21359c6f9fa4203efd41549cc0c0925). В архиве нет готового QEMU. Скрипт `lab/build_qemu.py` относится к старому дереву сборки Windows.
