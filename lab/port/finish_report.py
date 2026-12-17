"""Generate the local R2/R3 user docs and integrity manifests for this lab."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
dev=root/'Z30-DEV'
for version in [2,3]:
    kit=root/('Z30-R'+str(version))
    modules=['GUIDES','SNAKE']+(['LEVEL','DENDY'] if version==3 else [])
    status='Текущий комплект для эмулятора.' if version==3 else 'Старая версия для сравнения. Последняя версия находится в [Z30-R3](../Z30-R3/README-RU.md).'
    intro=f"""# Nikon Z30 C1.20 · R{version}

**Не прошивать камеру.** {status} Запись Open Gate 3840×2560 25p и 3216×2160 30p в этом комплекте не включена. На физической Z30 он не испытывался. Не смешивайте файлы с прошивкой Z50.

## Что внутри

"""
    body=(dev/'README-RU.md').read_text('utf8').split('## Состав')[1].split('## Проверка')[0].strip()
    body+=r"""

- SNAKE.PAT использует ядро Snake проекта Z50. В меню Snake выбирается Easy или Normal. Fn1 поворачивает влево, Fn2 вправо относительно направления движения. Обе кнопки одновременно ставят на паузу и снимают с неё. Restart начинает игру заново, Stop выключает. Ввод проверен имитацией. Функции штатных кнопок не перехватываются, поэтому возможны конфликты на камере.
"""
    if version==3:
        body+=r"""
- LEVEL.PAT показывает 15 градаций серого, красного, зелёного и синего в режимах Full и Inset. Форма шкал соответствует исходнику Z50. Реальная цветопередача дисплея не измерялась.
- DENDY.PAT содержит ядро NES из проекта Z50. TEST.RLE содержит собственный тестовый картридж проекта. Проверяются прокрутка, спрайты и сброс. В Dendy test пара Fn1 и Fn2 задаёт Left / Right, A / B или Start / Select. Вывод 256×240 без звука. Произвольные ROM, Bluetooth и полноценное управление не подключены. При ошибке чтения видна красная полоса. Модуль проверяет размер, распаковку и контрольную сумму картриджа.

Все модули выключены в начале. Страницы регистрируются через API Wonder Lantern. В стенде вызываются зарегистрированные функции, реальное прохождение меню кнопками не проверено. Рисование рассчитано на фоторежим Live View. Включайте по одному модулю, иначе изображения могут перекрываться.

## Результаты

В [журнале ARM](../port/r3/report.json) есть 43 проверки отрисовки и состояний. Образ [FAT32](../port/r3-fat.json) проверен по 24 файлам. Оригинальный загрузчик сборки с тестовыми службами ОС и файловой системы загрузил WL.PATCH и четыре модуля. Рисование перехвачено до GPU. В QEMU с помощью хоста открыто [штатное меню](../session/.local/r3-verified/01-menu.png). Чтение SD в этом профиле не зафиксировано.

[Сетка](../port/r3/spiral.png) · [Snake](../port/r3/snake-left.png) · [LEVEL](../port/r3/level-full.png) · [Dendy](../port/r3/nes-right.png) · [Перенос Open Gate](../OPEN-GATE-RU.md)

В отдельной сборке со встроенным Photo LUT выполнено 34 побайтовых сравнения с эталоном для 17 профилей на NV12 и NV16. В R3 подтверждена целостность файлов на карте. Применение LUT при записи видео не реализовано.

## Как проверить на этом ПК

Из папки Z30-lab запустите в PowerShell

    .\check-r3.ps1

Для проверки только контрольных сумм из папки Z30-R3 выполните

    py -3.12 -B verify.py

Проверка рассчитана на локальные файлы и инструменты, перечисленные в [отчёте](../REPORT-RU.md). Чтобы пересобрать добавленные модули из папки Z30-lab при наличии этих инструментов и настроенного PATH, выполните

    py -3.12 -B port/make_r2.py ../../z50-apps-menu
    py -3.12 -B port/make_r3.py ../../z50-apps-menu

Команды пересобирают модули в существующих рабочих папках. Манифест описывает проверенную сборку. После изменения исходников образ карты и контрольные суммы могут не совпасть.

## Чего ещё нет

Полный API NKA, 10 меню и 10 приложений YA, автоматические калибровки CAL, видеоприменение LUT и исправление YA ISP READY пока не перенесены. Вывод про 4K касается функций в эмуляции. В R3 нет переключателя Open Gate.
"""
    (kit/'README-RU.md').write_text(intro+body,'utf8')
    script=(dev/'verify.py').read_text('utf8').split("print('PASS files only")[0]
    script+=f"""names={modules!r}
mods=r/'Z30/MODS'
lst=[x.strip() for x in (mods/'MODS.LST').read_text().splitlines() if x.strip() and not x.startswith('#')]
need(lst==[n+'.PAT' for n in names],'module list')
need(set(manifest)=={{p.relative_to(r).as_posix() for p in r.rglob('*') if p.is_file() and p.name!='manifest.json' and '__pycache__' not in p.parts}},'unexpected or missing files')
print('PASS R{version} files only. Open Gate disabled. No camera test.',names)
"""
    (kit/'verify.py').write_text(script,'utf8')
    hashes={p.relative_to(kit).as_posix():sha(p) for p in kit.rglob('*') if p.is_file() and p.name!='manifest.json'}
    if version==3:
        assert {k:v for k,v in hashes.items() if k.startswith('Z30/')}==json.loads((root/'port/r3-fat.json').read_bytes())
    (kit/'manifest.json').write_text(json.dumps(hashes,sort_keys=True,indent=2),'utf8')

