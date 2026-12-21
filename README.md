# Отлив — кинематографичная сцена на Unreal Engine 5.8

## Сцена 2 · Падение Луны · Горизонт

**[Скачать игру для Windows x64 · 687 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-Win64.zip)** · [Обновление](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-Update.zip) · [Для YouTube](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-YouTube.zip) · [Все файлы](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.3-scene2-horizon)

**Горизонт 1.3** сохраняет время каждого дубля в папке `Takes`. После финала `Priliv.exe` выдерживает четыре секунды на чёрном экране и закрывается. В `Chapters.exe` можно вернуться к выбранной главе, выйти из игры или оставить чёрный экран до Alt + F4. Сцену и её звук сохранили из версии 1.2.1 с исправленным фалом.

Для установленной **1.2.1** достаточно [обновления на 7,6 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-1.2.1-to-1.3.zip). Для **1.2 и более ранних версий** скачайте [обновление на 60 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-Update.zip). Закройте игру и распакуйте выбранный архив с заменой в папку рядом с `Scenes.exe`. В полную сборку входят все обновления и папка `YouTube`.

Сцена длится **11 минут 30 секунд**. Распакуйте весь ZIP и запустите **Priliv.exe** из папки `Priliv`. Мышью можно осмотреться. Если её не двигать, камера сама проследит за Луной. В **Chapters.exe** выберите [08:28 · Главный удар](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-Chapters.png) и 93°, чтобы начать за шесть секунд до столкновения.

| [08:40 · Луна и шаттл](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-08m40.png) | [09:19 · Ночная сторона](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-09m19.png) | [10:07 · Третья глыба](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-10m07.png) |
|---|---|---|
| ![Край атмосферы и шаттл](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-08m40.png) | ![Выброс на ночной стороне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-09m19.png) | ![Третий удар](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-10m07.png) |

[Исходники с таблицами](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-Source.zip) · [Как собрать проект](Build/PrilivSvet/README.md) · [Проверить SHA-256](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.3-scene2-horizon/Priliv-Horizon-SHA256.txt)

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
