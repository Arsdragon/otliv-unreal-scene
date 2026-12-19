# Прилив · Свет

«Падение Луны» — интерактивная вторая сцена для Windows x64. Полный проход занимает 11 минут 30 секунд. Камеру можно поворачивать мышью или оставить автоматический обзор. В эпилоге видна Земля без надписи и интерфейса.

**[Скачать «Падение Луны» для Windows x64](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.1-scene2-svet/Priliv-Svet-Win64.zip)** · [Скриншоты и обновление](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.1-scene2-svet) · [Главы и субтитры для YouTube](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.1-scene2-svet/Priliv-Svet-YouTube.zip)

![Распад Луны на фоне Земли](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.1-scene2-svet/Priliv-Svet-06m54.png)

## Как играть

В полной сборке распакуйте каталог `Priliv` целиком и откройте **Priliv.exe**. Для выбора одного из 18 стартов и угла обзора в 74°, 93° или 106° запустите **Chapters.exe**. [Подробности управления](ПРИЛИВ.txt).

## Для монтажа

В [YouTube](YouTube) есть 24 готовые метки глав, русские субтитры в формате SRT и автономная страница для подстройки времени. Сохраните `priliv_log.txt` из каталога игры до следующего запуска. Откройте `Priliv-Svet-Sync.html` в браузере, выберите журнал и укажите момент начала первой подходящей реплики в вашей записи. Страница пересчитает время и позволит скачать оба файла. Журнал обрабатывается локально. Для каждого отдельного дубля нужен свой журнал.

## Основа

Пакет собирается поверх [v1.0-scene2](https://github.com/Arsdragon/otliv-unreal-scene/tree/v1.0-scene2), коммит `177da28fc8b63596cc36686e91ad666f952f61c2`. В нём сохранены исполняемый модуль Unreal Engine 5.8.4, звук и исходный основной контейнер. Загрузчики, геометрия для DirectX 11, параметры материалов, таблицы сцены, света и звука собираются отдельно. Оригинальные файлы первой сцены и редакторский проект остаются на месте.

Смена положения небесных тел и длительность событий подчинены сюжету. Границы раскола, инерция, касания и момент полного погружения рассчитываются по форме объектов. Это художественная постановка.

## Сборка

1. Распакуйте оригинальный [архив Windows v1.0](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.0-scene2/Otliv-Priliv-Windows-v1.0.zip). Сохраните отдельную чистую копию.
2. Используйте 64-разрядный Python 3.12, [retoc 0.1.5](https://github.com/trumank/retoc) и [repak 0.2.3](https://github.com/trumank/repak) с поддержкой Oodle. Бинарные файлы этих инструментов в исходники не входят. Для распаковки групп материалов укажите путь к установленной библиотеке Oodle в переменной `PRILIV_OODLE`, если она находится вне каталога retoc и системного пути поиска библиотек.
3. В каталоге с этим README укажите пути к оригинальным данным и инструментам.

```sh
python -m pip install -r requirements.txt
python BuildSvet.py /path/to/Windows/Scenes/Content/Paks ./SvetPaks --retoc /path/to/retoc --repak /path/to/repak
```

Сборщик сверяет файлы релиза по SHA-256, заменяет 81 запись, проверяет размещение и хеши BLAKE3 и собирает таблицы эпизода. В выходном каталоге будут `Scenes-Windows.pak`, `Scenes-Windows.utoc` и `Scenes-Windows_s1.ucas`. Скопируйте все три в `Scenes/Content/Paks` рабочей копии игры. Оставьте `Scenes-Windows.ucas` и оба файла `global` на месте.

Загрузчики для Windows собираются из `Launcher`. В MSYS2 MinGW64 запустите `build.cmd` через cmd.exe. В Linux x86-64 с GCC и binutils MinGW-w64 выполните `bash Launcher/make.sh`. Скопируйте `Priliv.exe`, `Chapters.exe` и `ПРИЛИВ.txt` в каталог рядом с `Scenes.exe`.

## Архивы для Windows

Чтобы упаковать готовые загрузчики и данные сцены, запустите из этого каталога

```sh
python PackSvet.py /path/to/Windows ./SvetPaks ./Dist
```

Первый параметр указывает на папку оригинала с `Scenes.exe`. На этапе упаковки сборщик сверяет SHA-256 исходных файлов, проверяет секции IoStore и включает в игру только 30 файлов из списка `ConfigPack/v1.0-scene2.json` и шесть файлов новой версии. После записи он считывает каждый элемент ZIP и сверяет его с источником. Для повторного запуска укажите пустую папку. Параметры `--only Update` и `--only Win64` позволяют собрать архивы отдельно.

## Работа над сценой

| Путь | Содержимое |
|---|---|
| `Project/Scripts/scene2/priliv_cut.py` | 41 сюжетная отметка, движение, 12 звуковых слоёв, 81 эффект и 16 реплик |
| [`Shaders`](Shaders) | Исходники материалов SM5 и проверенные данные компиляции |
| `visor.py`, `priliv_light.py` | Повороты камеры, свет, экспозиция и чистый финал |
| `roche_orbit.py`, `crust.py`, `roche_velocity.json` | 36 тел, состыкованная поверхность, вращение и контакт с Землёй |
| `roche_fx.py`, `secondary.py`, `trails.py` | Пыль, выбросы, метеоры и локальные удары |
| `tools/ground.py`, `tools/faults.py`, `tools/spray.py` | Геометрия трещин, нагрев, осколки и пылевые струи |
| `tools/arrival.py`, `tools/flystone.py` | Финальная глыба и пять камней ближнего плана |
| `tools/suit.py`, `tools/trim.py`, `tools/relay.py` | Скафандр, шкала на рукаве и блок БР-2 |
| `Launcher` | Два загрузчика Win64 и 18 кадров из игры |

Для проверки отредактированной постановки без запуска игры экспортируйте таблицы с шагом 50 мс и запустите тесты.

```sh
python Project/Scripts/scene2/priliv_cut.py
python Test.py
python TestArrival.py
python VerifyPartition.py /path/to/Windows/Scenes/Content/Paks ./SvetPaks
```

После экспорта можно использовать ключ `--prebaked` сборщика. Экспорт содержит 13 801 строку, 1 278 столбцов и 375 каналов. В Git хранятся генераторы. Содержимое `Project/Content/Scene2/Data` можно получить первой командой выше.

Для дополнительной проверки пересечений на каждом отсчёте установите `python-fcl==0.7.0.11` и запустите `python CheckSolids.py`. Тест учитывает соприкосновения частей в первые секунды раскрытия разлома.

Исходники включают рассчитанные тени `Models/light.npz` и `Models/shallow.npz`. При изменении геометрии перчаток или близких камней можно повторить расчёт через Embree 4. Соберите `tools/occlusion.cpp` как разделяемую библиотеку с OpenMP, затем выполните `python tools/rebake.py ./shade.so` и `python tools/shadows.py ./shade.so ./cooked`. Для последней команды нужны пять исходных `SM_Boulder*.uasset`, извлечённых из релиза по идентификаторам из `tools/more_ids.json`.
