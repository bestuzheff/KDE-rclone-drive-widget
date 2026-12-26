# KDE Rclone Drive Widget

[Русский](#русский) · [English](#english)

A KDE Plasma 6 widget that monitors `rclone bisync` with Google Drive running as a systemd user service.

| Collapsed (default) | Expanded |
| --- | --- |
| ![Collapsed view](docs/preview.png) | ![Expanded view](docs/preview-expanded.png) |

---

## Русский

Виджет для панели и рабочего стола KDE Plasma 6, который следит за `rclone bisync` с Google Drive, запущенным через пользовательские юниты systemd.

### Что показывает

- сворачиваемую карточку: в свёрнутом виде остаются шапка, статус, последняя синхронизация (или прогресс) и основные кнопки; квота и дополнительные кнопки открываются стрелкой в шапке;
- статус: синхронизировано, идёт синхронизация, ошибка, пауза, ожидание;
- время последней синхронизации, её длительность и результат;
- перенесённые и удалённые файлы, объём, скорость, ETA, проверенные файлы;
- сколько осталось до следующего запуска таймера;
- квоту Google Drive: занято/всего, свободно, корзина;
- ошибку последнего запуска (если он завершился неудачно);
- компактный вид для панели: иконка `folder-cloud` с цветной точкой статуса и подробным tooltip.

### Что умеет

- **Сворачиваться и разворачиваться** — стрелка в шапке скрывает или показывает квоту, подробности и кнопки папки, RcloneView и журнала. Состояние запоминается.
- На рабочем столе высота виджета автоматически подстраивается под свёрнутое или развёрнутое содержимое; ширина остаётся той, которую вы выбрали.
- **Синхронизировать** / **Повторить** — запускает службу синхронизации сейчас.
- **Пауза / Возобновить** — останавливает и снова запускает systemd-таймер автоматической синхронизации.
- **Обновить квоту** — принудительно обновляет данные о хранилище (обычно квота обновляется в фоне каждые 5 минут).
- **Открыть локальную папку** — через `xdg-open`.
- **Открыть RcloneView** — если найден `rclone_view.desktop`.
- **Открыть журнал** — запускает Konsole с `journalctl --user -u <служба> -f`.

### Требования

- KDE Plasma 6 (проверялось на Plasma 6.8.4, Manjaro Linux);
- `rclone` в `PATH` (проверялось на rclone 1.76.1);
- `python3` — используется только стандартная библиотека;
- пользовательские юниты systemd, по умолчанию:
  - `rclone-bisync.service` — `rclone bisync <локальная папка> <remote>: ...`;
  - `rclone-bisync.timer` — запускает службу по расписанию;
- необязательно: `xdg-open` для кнопки папки, `konsole` для кнопки журнала, `gtk-launch` или `kioclient` + `rclone_view.desktop` для кнопки RcloneView.

Виджет рассчитан именно на синхронизацию через systemd-службу (`rclone bisync`), а не на задания внутри RcloneView. Remote и локальная папка автоматически определяются из `ExecStart` службы.

### Установка

```bash
cd ~/dev/KDE-rclone-drive-widget
./install.sh
```

Скрипт копирует пакет в `~/.local/share/plasma/plasmoids/org.bestuzheff.rclonedrive` через `kpackagetool6`.

После установки:

1. Правый клик по панели или рабочему столу → **Добавить виджет…** (или «Добавить на рабочий стол»).
2. Найдите **Rclone Google Drive** и добавьте его на панель или рабочий стол.
3. Клик по иконке на панели откроет всплывающую карточку. На рабочем столе карточка видна сразу.

Если виджет уже был добавлен и вы обновили код, перезапустите `plasmashell` или перезайдите в сеанс, чтобы Plasma перечитала QML.

### Настройка

Правый клик по виджету → настроить:

- **Служба systemd** — по умолчанию `rclone-bisync.service`;
- **Таймер systemd** — по умолчанию `rclone-bisync.timer`;
- **Remote rclone** — пусто = определить из команды службы (например, `gdrive`);
- **Локальная папка** — пусто = определить из команды службы (например, `~/GoogleDrive`);
- **Обновлять статус** — период опроса в секундах (по умолчанию 2);
- **Вид** — галочка «Свёрнутый — только статус и основные кнопки». Она отражает текущее состояние карточки; развернуть или свернуть её можно также стрелкой в шапке.

### Как это работает

- QML-виджет периодически запускает `contents/tools/rclone-drive-helper.py` через `Plasma5Support.DataSource` с движком `executable`.
- Помощник читает состояние службы и таймера через `systemctl --user show` и `systemctl --user list-timers --output=json`.
- Статистика rclone и текст ошибок берутся из пользовательского журнала (`journalctl --user -u <служба> -o json`), записи фильтруются по `_SYSTEMD_INVOCATION_ID`, чтобы не смешивать разные запуски.
- Квота запрашивается через `rclone about <remote>: --json` в отдельном фоновом процессе и кэшируется в `~/.cache/rclone-drive-widget/quota-<remote>.json` (права `0600`). Кэш обновляется раз в 5 минут; при ошибке сети показываются последние удачные данные и текст ошибки.
- На рабочем столе Plasma хранит сохранённую геометрию виджета и сама не уменьшает его при изменении содержимого. Поэтому при сворачивании, разворачивании или изменении высоты карточки виджет через менеджер компоновки рабочего стола подгоняет свою высоту под содержимое; ширина сохраняется. Всплывающая карточка на панели подстраивается штатными средствами Plasma.
- Пароли и токены rclone виджет не читает и не хранит.

#### Почему во время синхронизации прогресс сначала неизвестен

По умолчанию rclone печатает статистику раз в минуту, поэтому для коротких запусков (несколько секунд) виджет показывает только таймер выполнения и индикатор ожидания, а итог — сразу после завершения. Если нужен прогресс каждые несколько секунд, добавьте в `ExecStart` службы флаг `--stats=5s`; виджет разбирает многострочную статистику rclone.

#### Пауза таймера

Кнопка паузы выполняет `systemctl --user stop rclone-bisync.timer`. Таймер остаётся включённым (`enabled`), поэтому после перезахода в систему он снова начнёт работать; для постоянного отключения используйте `systemctl --user disable --now rclone-bisync.timer`. Кнопка «Возобновить» запускает таймер снова; первый запуск после возобновления произойдёт согласно `OnActiveSec` (у стандартного юнита — через 1 минуту).

### Разработка и проверка

```bash
./tests/run.sh
```

- `tests/test_helper.py` — 23 unit-теста парсинга `ExecStart`, статистики rclone, журнала, состояний systemd и кэша квоты;
- `tests/logic_test.qml` — проверка логики представления (`logic.js`) в Qt 6 QML runtime.

Проверка синтаксиса QML:

```bash
qmllint -I /usr/lib/qt6/qml package/org.bestuzheff.rclonedrive/contents/ui/*.qml
```

Ручной запуск без установки (нужен `plasmoidviewer` из `plasma-sdk`):

```bash
plasmoidviewer -a org.bestuzheff.rclonedrive -f planar -s 360x420
```

### Удаление

```bash
./uninstall.sh
```

### Структура

```text
package/org.bestuzheff.rclonedrive/
├── metadata.json
└── contents/
    ├── config/                 # KConfig-схема и страница настроек
    ├── tools/
    │   └── rclone-drive-helper.py
    └── ui/
        ├── main.qml            # PlasmoidItem, опрос, действия, размер на рабочем столе
        ├── CompactRepresentation.qml
        ├── FullRepresentation.qml
        ├── IconButton.qml
        ├── Meter.qml
        ├── ConfigGeneral.qml
        └── logic.js            # форматирование и вычисление состояний
```

### Лицензия

MIT — см. [LICENSE](LICENSE).

---

## English

A KDE Plasma 6 panel and desktop widget that monitors `rclone bisync` with Google Drive running as a systemd user service.

### What it shows

- a collapsible card: collapsed mode keeps the header, status, last sync (or live progress) and primary controls; storage quota and extra buttons are revealed with the chevron in the header;
- status: synced, syncing, error, paused, waiting;
- time and duration of the last sync and its result;
- transferred and deleted files, transferred bytes, speed, ETA, checked files;
- countdown to the next timer run;
- Google Drive quota: used/total, free space, trash;
- the error of the last failed run;
- a compact panel representation: a `folder-cloud` icon with a coloured status dot and a detailed tooltip.

### Features

- **Collapse / expand** — the chevron in the header hides or reveals the quota card, last-run details and the folder, RcloneView and journal buttons. The state is remembered.
- On the desktop, the widget height automatically follows the collapsed or expanded content; the width you chose is preserved.
- **Sync now** / **Retry** — starts the sync service immediately.
- **Pause / Resume** — stops and restarts the systemd timer that schedules automatic syncs.
- **Refresh quota** — forces a storage quota update (normally refreshed in the background every 5 minutes).
- **Open local folder** — via `xdg-open`.
- **Open RcloneView** — if `rclone_view.desktop` is installed.
- **Open journal** — opens Konsole with `journalctl --user -u <service> -f`.

### Requirements

- KDE Plasma 6 (tested on Plasma 6.8.4, Manjaro Linux);
- `rclone` in `PATH` (tested with rclone 1.76.1);
- `python3` (standard library only);
- systemd user units, by default:
  - `rclone-bisync.service` — `rclone bisync <local folder> <remote>: ...`;
  - `rclone-bisync.timer` — schedules the service;
- optional: `xdg-open` for the folder button, `konsole` for the journal button, `gtk-launch` or `kioclient` + `rclone_view.desktop` for the RcloneView button.

The widget is designed for syncs driven by a systemd user service (`rclone bisync`), not for jobs configured inside RcloneView. The remote and local folder are detected automatically from the service's `ExecStart` line.

### Installation

```bash
cd ~/dev/KDE-rclone-drive-widget
./install.sh
```

The script installs the package into `~/.local/share/plasma/plasmoids/org.bestuzheff.rclonedrive` using `kpackagetool6`.

After installation:

1. Right-click the panel or desktop → **Add Widgets…** (or **Add to Desktop**).
2. Find **Rclone Google Drive** and add it to the panel or desktop.
3. Clicking the panel icon opens the popup card. On the desktop, the card is always visible.

If you update the code while the widget is already placed, restart `plasmashell` or log out and back in so Plasma reloads the QML.

### Configuration

Right-click the widget → configure:

- **systemd service** — defaults to `rclone-bisync.service`;
- **systemd timer** — defaults to `rclone-bisync.timer`;
- **rclone remote** — empty = detect from the service command (for example, `gdrive`);
- **local folder** — empty = detect from the service command (for example, `~/GoogleDrive`);
- **refresh interval** — status polling interval in seconds (default 2);
- **View** — the checkbox "Collapsed — status and primary controls only" mirrors the current card state; you can also toggle it with the chevron in the header.

### How it works

- The QML widget periodically runs `contents/tools/rclone-drive-helper.py` through `Plasma5Support.DataSource` with the `executable` engine.
- The helper reads service and timer state with `systemctl --user show` and `systemctl --user list-timers --output=json`.
- rclone stats and error messages are parsed from the user journal (`journalctl --user -u <service> -o json`), filtered by `_SYSTEMD_INVOCATION_ID` so different runs are never mixed.
- The quota is requested with `rclone about <remote>: --json` in a background process and cached in `~/.cache/rclone-drive-widget/quota-<remote>.json` (mode `0600`). The cache is refreshed every 5 minutes; on network errors the last successful data is shown together with the error text.
- On the desktop, Plasma stores the widget geometry and does not shrink it when its content becomes smaller. When the card is collapsed, expanded or changes height for any other reason, the widget asks the desktop layout manager to fit the height to the content; the width is preserved. The panel popup is resized by Plasma's standard popup logic.
- The widget never reads or stores rclone passwords or tokens.

#### Why progress is initially unknown during a sync

By default rclone prints stats once per minute, so for short runs (a few seconds) the widget shows only an elapsed-time indicator and the result as soon as the run finishes. If you want progress every few seconds, add `--stats=5s` to the service's `ExecStart`; the widget parses rclone's multi-line stats output.

#### Timer pause

Pause runs `systemctl --user stop rclone-bisync.timer`. The timer stays `enabled`, so it will be active again after the next login. For a permanent opt-out use `systemctl --user disable --now rclone-bisync.timer`. Resume starts the timer again; the first run after resuming follows `OnActiveSec` (1 minute for the default unit).

### Development and testing

```bash
./tests/run.sh
```

- `tests/test_helper.py` — 23 unit tests covering `ExecStart` parsing, rclone stats, journal parsing, systemd states and the quota cache;
- `tests/logic_test.qml` — presentation logic tests (`logic.js`) in the Qt 6 QML runtime.

Lint the QML:

```bash
qmllint -I /usr/lib/qt6/qml package/org.bestuzheff.rclonedrive/contents/ui/*.qml
```

Run without installing (requires `plasmoidviewer` from `plasma-sdk`):

```bash
plasmoidviewer -a org.bestuzheff.rclonedrive -f planar -s 360x420
```

### Uninstall

```bash
./uninstall.sh
```

### Layout

```text
package/org.bestuzheff.rclonedrive/
├── metadata.json
└── contents/
    ├── config/                 # KConfig schema and settings page
    ├── tools/
    │   └── rclone-drive-helper.py
    └── ui/
        ├── main.qml            # PlasmoidItem, polling, actions, desktop sizing
        ├── CompactRepresentation.qml
        ├── FullRepresentation.qml
        ├── IconButton.qml
        ├── Meter.qml
        ├── ConfigGeneral.qml
        └── logic.js            # formatting and state derivation
```

### License

MIT — see [LICENSE](LICENSE).
