# Падение Луны · Горизонт

Интерактивная вторая сцена для Windows x64. Вы находитесь снаружи станции «Маяк». Луна закрывает Солнце, на поверхности проступают раскалённые трещины, а обломки задевают станцию. После обрыва фала перед вами открывается горизонт Земли.

**11 минут 30 секунд** · 18 точек старта · 3 угла обзора · русский звук

**[Скачать игру для Windows x64 · 687 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-Win64.zip)** · [Обновление](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-Update.zip) · [Для YouTube](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-YouTube.zip) · [Все файлы](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.2.1-scene2-horizon)

**Горизонт 1.2.1** исправляет обрыв фала на 08:16. После того как астронавт отпускает поручень, трос втягивается и оставляет открытым вид на столкновение. Если у вас уже установлена версия 1.2, скачайте [исправление на 25,5 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-1.2-to-1.2.1.zip). Закройте игру и распакуйте архив с заменой в папку с `Priliv.exe`. В полной сборке и обновлении для более ранних версий исправление уже есть.

| [08:40 · Луна и шаттл](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-08m40.png) | [09:19 · Ночная сторона](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-09m19.png) | [10:07 · Третья глыба](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-10m07.png) |
|---|---|---|
| ![Край атмосферы и шаттл](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-08m40.png) | ![Выброс на ночной стороне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-09m19.png) | ![Третий удар](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-10m07.png) |

В версии «Горизонт» первую вспышку видно на линии касания планет. На 08:40 перед зрителем проходит шаттл. На 09:16 вторая глыба достигает ночной стороны Земли, а на 10:03 третий удар виден над освещёнными облаками. Это сцена в реальном времени. Поверните камеру мышью или оставьте её неподвижной для автоматического обзора.

**SHA-256 полного архива**

`b03b2336411cc324fc3f905820f01bc0fa54ff5eba3c4d16633bf67bf4a655fc`

[Суммы всех архивов](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-SHA256.txt) · [Код с рассчитанными таблицами](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.2.1-scene2-horizon/Priliv-Horizon-Source.zip) · [Версия «Свет»](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.1-scene2-svet)

## Как играть

В полной сборке распакуйте каталог `Priliv` целиком и откройте **Priliv.exe**. Для выбора одного из 18 стартов и угла обзора в 74°, 93° или 106° запустите **Chapters.exe**. Для съёмки удара выберите «Главный удар» с 08:28 и 93°. Стартовая заставка и финальные титры отключены. [Подробности управления](ПРИЛИВ.txt).

## Для монтажа

В [YouTube](YouTube) есть 24 готовые метки глав, русские субтитры в формате SRT и автономная страница для подстройки времени. Сохраните `priliv_log.txt` из каталога игры до следующего запуска. Откройте `Priliv-Horizon-Sync.html` в браузере, выберите журнал и укажите момент начала первой подходящей реплики в вашей записи. Страница пересчитает время и позволит скачать оба файла. Журнал обрабатывается локально. Для каждого отдельного дубля нужен свой журнал.

## Основа

Пакет собирается поверх [v1.0-scene2](https://github.com/Arsdragon/otliv-unreal-scene/tree/v1.0-scene2), коммит `177da28fc8b63596cc36686e91ad666f952f61c2`. В нём сохранены исполняемый модуль Unreal Engine 5.8.4, звук и исходный основной контейнер. Загрузчики, геометрия для DirectX 11, параметры материалов, таблицы сцены, света и звука собираются отдельно. Оригинальные файлы первой сцены и редакторский проект остаются на месте.

Границы разломов, вращение, касания и момент полного погружения рассчитываются по форме объектов. Сценарий сжимает время и меняет орбиты ради постановки. Это художественная реконструкция.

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
| `horizon.py`, `descent.py` | Полёт камеры и шаттла, положение Земли и Солнца, три главных столкновения и движение мелких обломков |
| `roche_orbit.py`, `crust.py`, `roche_velocity.json` | Состыкованная поверхность, вращение и траектории 36 тел |
| `tools/orbiter.py`, `tools/tag.py` | Геометрия шаттла и параметры мешей планет |
| `tools/skyline.py` | Карта глубины для самозатенения последнего осколка |
| `roche_fx.py`, `secondary.py`, `trails.py` | Пыль, выбросы, метеоры и локальные удары |
| `tools/ground.py`, `tools/faults.py`, `tools/spray.py` | Геометрия трещин, нагрев, осколки и пылевые струи |
| `tools/arrival.py`, `tools/flystone.py` | Финальная глыба и пять камней ближнего плана |
| `tools/suit.py`, `tools/trim.py`, `tools/relay.py` | Скафандр, шкала на рукаве и блок БР-2 |
| `Launcher` | Два загрузчика Win64 и 18 кадров из игры |

## Материалы DirectX 11

Семь пиксельных шейдеров используют исходные параметры сцены. `Lunar` и `Mantle` отвечают за наружную и внутреннюю стороны лунной коры, `Ocean` и `Limb` за Землю и атмосферу. `Impact` рассчитывает рассеяние света в облаке раскалённого вещества, `Ejecta` подсвечивает выброшенные камни, `Basalt` затеняет пролетающие рядом глыбы.

В обычной сборке используются скомпилированные файлы DXBC из JSON. Сборщик сверяет SHA-256 исходного кода и байтов шейдера, проверяет сигнатуры и сохраняет расположение ресурсов Unreal. После правок HLSL пересоберите только изменённые материалы через `fxc` из Windows SDK. Пример для облака выброса

```bat
fxc /T ps_5_0 /E main /O3 /Qstrip_reflect /Qstrip_debug /Qstrip_priv /Fo Impact.cso Shaders\Impact.hlsl
python tools\materials.py Impact Impact.cso
```

## Тесты

Тест фала проверяет два варианта запуска. При полном проходе движок запоминает длину троса в момент обрыва. При старте со следующей главы остаётся штатная длина 85 см. В обоих случаях после 08:19,5 все восемь звеньев с учётом провисания и колебаний должны остаться за плоскостью камеры. Для визуальной проверки запустите «Обрыв фала» в 08:10 и дождитесь пролёта шаттла на 08:40.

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
