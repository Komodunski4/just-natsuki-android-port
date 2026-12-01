# Just Natsuki — Android Port (RU)

Неофициальный порт **Just Natsuki (v1.3.5)** с интегрированным официальным набором нарядов **Outfit Pack v1.3.1** на Android и полным переводом на русский язык.

## Что внутри

- **База:** Just Natsuki v1.3.5 + Outfit Pack v1.3.1 (`jno-1.3.1`) поверх Doki Doki Literature Club!
- **Android:** поддержка современных версий Android (`compileSdk 35` / `targetSdk 35`, 16 КБ страницы памяти для Android 15–16), `arm64-v8a` / `armeabi-v7a` / `x86_64`, меню порта `⚙ Порт` (создание/удаление `party_supplies.nats`, шкала привязанности, переключатели HUD/бэкапа/языка), экранная клавиатура с русской раскладкой ЙЦУКЕН, автоматическая распаковка игрового бандла при первом запуске и авто-бэкап сохранений в `Documents/JustNatsuki_RU`. Отдельный `applicationId` (`com.justnatsuki.androidport`) позволяет устанавливать порт рядом с Monika After Story и Just Yuri.
- **Русификация:** полный перевод на русский язык (диалоги, темы `Поговорить`, меню, настройки, 6 стихотворений, мини-игры Блэкджек и Snap, наряды, интерфейс и уведомления). В меню `⚙ Порт` можно в любой момент переключиться между `Русский` и `English`.
- **Шрифты:** подключены кириллические шрифты для интерфейса, диалогов, стихов и консоли без артефактов и «квадратов».

## Структура

- `staged_jn/` — подготовленные файлы игры, переводы (`game/tl/russian/`), локализационные правки (`game/aa_early/00_localization_jn_ru.rpy`) и Android-интеграция (`game/4-android.rpy`).
- `android-project/` — Gradle-проект для сборки APK (`jn_bundle.zip` и `ddlc_rpas.zip` кладутся в `app/src/main/assets/`).
- `tools/` — скрипты подготовки бандла и сборки локализации.

## Сборка APK

1. Соберите `jn_bundle.zip` из `staged_jn/` (и положите оригинальный `ddlc_rpas.zip` в `android-project/app/src/main/assets/`):
```bash
(cd staged_jn && zip -r ../android-project/app/src/main/assets/jn_bundle.zip characters custom_outfits custom_music custom_wearables game)
```

2. Соберите APK:
```bash
cd android-project
./gradlew assembleRelease
```

Готовый APK появится по пути:
`android-project/app/build/outputs/apk/release/app-release.apk`

## Кредиты

- **Портирование и русификация:** [@Q_Qmod](https://t.me/Q_Qmod)
- **Telegram-канал с портами:** [@frostbyteport](https://t.me/frostbyteport)
- **Оригинальный мод:** Just Natsuki Dev Team
- **Outfit Pack v1.3.1:** RaionArt
- **Оригинальная игра:** Doki Doki Literature Club! (Team Salvato)

> Фанатский некоммерческий порт. Все права на оригинальную игру и модификацию принадлежат их авторам.
