# Отлив — кинематографичная сцена на Unreal Engine 5.8

## Сцена 2 · Падение Луны · Горизонт

**[Скачать игру для Windows x64 · 688 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-Win64.zip)** · [Обновление · 60,6 МБ](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-Update.zip) · [Все файлы 1.4](https://github.com/Arsdragon/otliv-unreal-scene/releases/tag/v1.4-scene2-horizon)

**Горизонт 1.4** · 11 минут 30 секунд · Unreal Engine 5.8.4

Вы снаружи станции «Маяк». Луна закрывает Солнце. По коре бегут трещины, из них вырываются пыль и камни. Когда страховочный фал рвётся, вы видите, как над Землёй разваливаются три огромные глыбы.

| [02:34 · Руки на поручне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-02m34.png) | [06:25 · Раскол коры](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-06m25.png) | [08:40 · Луна и шаттл](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-08m40.png) |
| --- | --- | --- |
| ![Две перчатки на дуге поручня под Луной](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-02m34.png) | ![Раскалённые трещины на Луне](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-06m25.png) | ![Пролёт шаттла перед расколотой Луной](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-08m40.png) |

**Новая установка.** Распакуйте весь архив в отдельную папку и запустите `Priliv/Priliv.exe`. Для обзора двигайте мышью. Если оставить мышь в покое, камера проследит за Луной. В `Chapters.exe` доступны 18 глав и три угла обзора — 74°, 93° и 106°.

**Обновление с предыдущих версий второй сцены, включая 1.3.** Закройте игру. Распакуйте `Priliv-Horizon-Update.zip` в папку, где лежит `Scenes.exe`. Подтвердите замену файлов. Установите все девять файлов вместе. В полную сборку обновление уже входит.

В `Chapters.exe` выберите **06:17 · Разрушение коры**, чтобы увидеть, как лунная кора расходится и из трещин вылетает порода. Для пролёта шаттла и разлёта обломков начните с **08:28 · Главный удар**. [Все ключевые моменты для съёмки](SCENE2.md).

[Выбор главы](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-Chapters.png) · [Материалы для YouTube](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-YouTube.zip) · [Исходники и таблицы сцены](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-Source.zip) · [Как собрать проект](Build/PrilivSvet/README.md) · [SHA-256 архивов](https://github.com/Arsdragon/otliv-unreal-scene/releases/download/v1.4-scene2-horizon/Priliv-Horizon-SHA256.txt)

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
