# Отлив — кинематографичная сцена на Unreal Engine 5.8

## Сцена 2 · Падение Луны · Горизонт

**[Скачать игру для Windows x64 · 691 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-Win64.zip)** · [Обновление · 63,4 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-Update.zip) · [Все файлы 1.5](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.5-scene2-horizon)

**[Руководство на русском языке · PDF, 28 страниц](Docs/Priliv-Horizon-Guide-RU.pdf)** · [Скачать PDF](https://raw.githubusercontent.com/Arsdragon/otliv-unreal-scene/main/Docs/Priliv-Horizon-Guide-RU.pdf)

В руководстве разобраны установка и обновление, 18 глав, запись дубля, синхронизация субтитров и сборка из исходников. Команды для повторного экспорта таблиц приведены на странице 27.

**Горизонт 1.5** · 11 минут 30 секунд · Unreal Engine 5.8.4

Вы снаружи станции «Маяк». Луна заслоняет Солнце, а вдоль трещин в коре взмывают пыль и камни. После обрыва страховочного фала можно поворачиваться вслед за обломками и смотреть, как они падают на Землю или уходят в космос.

### Исходники «Горизонта» 1.5

| Что нужно | Где взять |
|---|---|
| Изучить код на GitHub | [Код второй сцены](Build/PrilivSvet) · [Сценарий и движение](Build/PrilivSvet/Project/Scripts/scene2) · [Шейдеры](Build/PrilivSvet/Shaders) · [Меню и запуск](Build/PrilivSvet/Launcher) |
| Собрать версию 1.5 с готовыми таблицами | [Скачать исходники сцены · ZIP, 32,3 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-Source.zip) |
| Открыть обе сцены в Unreal Engine 5.8 | [Скачать весь проект · ZIP, 1,33 ГБ](https://github.com/Arsdragon/otliv-unreal-scene/archive/refs/tags/v1.5-scene2-horizon.zip) · [Project/Scenes.uproject](Project/Scenes.uproject) |

Для сборки «Горизонта» нужна [чистая сборка Windows 1.0](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.0-scene2/Otliv-Priliv-Windows-v1.0.zip). В компактный ZIP входят исходники из `Build/PrilivSvet` и три готовые таблицы для `BuildSvet.py --prebaked`. При сборке из репозитория запустите [сборщик без этого флага](Build/PrilivSvet/README.md#сборка), чтобы пересчитать таблицы.

### Кадры и запуск

| [06:25 · Трещины в коре](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-06m25.png) | [08:40 · Шаттл у места удара](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-08m40.png) | [09:21 · Удар на ночной стороне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-09m21.png) |
| --- | --- | --- |
| ![06:25 · Трещины в коре](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-06m25.png) | ![08:40 · Шаттл у места удара](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-08m40.png) | ![09:21 · Удар на ночной стороне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-09m21.png) |

**Новая установка.** Распакуйте папку `Priliv` целиком. Запустите `Priliv.exe` и двигайте мышью, чтобы осмотреться. Через `Chapters.exe` можно начать с любой из 18 глав. Файл `Scenes.exe` открывает первую сцену «Отлив».

**Обновление с 1.4 и более ранних выпусков второй сцены.** Закройте игру. Распакуйте `Priliv-Horizon-Update.zip` в папку с `Scenes.exe`, разрешите объединение папок и замену файлов. Оставьте на месте исходный `Scenes-Windows.ucas` и папку `Takes`. В полную сборку обновление уже входит.

**Чтобы увидеть новый раскол**, откройте в `Chapters.exe` главу «Главный удар» с 08:28. Для общего плана выберите 106°. Для крупного плана выберите 74° и после первого удара поверните камеру вправо и немного вниз. В 08:49 над краем Земли, правее центра кадра, появится светлая плита. Следите за ней ещё две секунды, чтобы увидеть, как части разлетаются и вращаются. В 09:06 следующий раскол произойдёт почти прямо перед наблюдателем.

[Выбор главы](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-Chapters.png) · [Для монтажа на YouTube](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-YouTube.zip) · [Контрольные суммы SHA-256](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.5-scene2-horizon/Priliv-Horizon-SHA256.txt) · [Описание сцены](SCENE2.md) · [Сборка](Build/PrilivSvet)

## Сцена 1

**Unreal Scenes**, сцена 1 «Отлив» («Low Tide»). Вид от первого лица, около 9 минут, зритель — наблюдатель.

Посадочный модуль «Чайка» садится на планету, целиком покрытую водой по колено. Пилот идёт за дроном-разведчиком
«Светляк» к обломкам старого зонда «НЕВОД-2». Вода начинает уходить к горизонту, а «горный хребет» вдали оказывается
волной высотой 2 километра. Ясный пастельный день сменяется штормом, ливнем и темнотой — и волна накрывает корабль.

## Как посмотреть

[Скачать «Отлив» для Windows](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene1/Otliv-Windows-v1.3.zip). Распаковать
и запустить `Windows/Scenes.exe`. Сцена начинается сама через пару секунд и идёт около 9 минут со звуком.

- В кабине камеру ведёт сюжет, а мышью можно всё время крутить головой.
- Пешком идёте сами: от открытого люка до возвращения в корабль — W A S D или стрелки и мышь. Сюжет идёт вместе
  с вами: дрон ждёт, если отстать, а на обратном пути, если стоять, сюжет сам доведёт до корабля. Проиграть нельзя.
- Выход — Alt+F4.

Рассчитана на компьютер с дискретной видеокартой (уровня RTX 2060 и выше; на мощной карте не проверялась).
На встроенной графике идёт рывками.

Черновой ролик со звуком: `Review/scene1/animatic/otliv_v3_sound_small.mp4`.

## Что внутри

| Папка | Что там |
|---|---|
| `Project/` | Проект Unreal Engine 5.8 (`Scenes.uproject`): уровень `/Game/Scene1/L_Otliv`, секвенс `SEQ_Otliv_RT`, материалы, звук. `Project/Scripts/scene1/` — Python-скрипты сборки сцены |
| `Models/` | Модели Blender: исходники `.blend` (`src`), скрипты сборки (`tools`), экспорт `.glb/.fbx` с текстурами и манифестами (`export`) |
| `Audio/scene1/` | Звук: скрипты синтеза окружения, эффектов и музыки, обработка голоса, тексты реплик, `CREDITS.md` |
| `Review/scene1/` | Ключевые кадры, раскадровки, проверочные снимки |
| `tools/ue_mcp/` | MCP-сервер для управления редактором Unreal через Python remote execution |
| `SCENE1.md` | Сценарий и техническое задание сцены |
| `CLAUDE.md` | Правила и заметки проекта |

## Как открыть проект

1. Установить Unreal Engine 5.8 (Epic Games Launcher).
2. Открыть `Project/Scenes.uproject`. Первый запуск долго компилирует шейдеры.

## Авторство и лицензии

Сценарий, модели, звук и код сделаны с нуля для этого проекта. Голос бортового компьютера — синтез Piper, голос
`ru_RU-dmitri-medium` (обучающие данные CC0); сама программа Piper в репозиторий не входит и скачивается скриптом
`Audio/scene1/tools/piper_get.sh`. Подробно — `Audio/scene1/CREDITS.md`.
