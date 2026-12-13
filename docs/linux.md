# Установка на Linux / WSL 2

[English](linux.en.md) · **Русский** · [README](../README.ru.md)

## 1. Подготовьте Linux

Для Windows сначала установите [WSL 2](windows.md) и откройте Ubuntu. Все команды, включая установку программ, вводите в Linux. Храните проект в домашней папке Linux, вне `/mnt/c`. Оставляйте дистрибутив запущенным во время сессии.

Установите [Node.js LTS и npm](https://nodejs.org/) и [cloudflared для Linux](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). Выберите пакет своего дистрибутива и архитектуры. Службу туннеля отдельно запускать не нужно. Ниже команды для Ubuntu и Debian. Для другого дистрибутива используйте аналогичные пакеты. Нужен Python 3.11 или новее.

```sh
sudo apt update
sudo apt install git python3 python3-venv bubblewrap libsecret-tools nano
python3 --version
node --version
cloudflared --version
npm install -g @openai/codex@0.177.3
codex --version
cd ~
```

Если npm не может записать файлы, воспользуйтесь установкой Node.js в профиле пользователя. Сам коннектор запускайте от обычного пользователя.

## 2. Создайте профиль и проверьте изоляцию

Если вы уже в папке проекта, начните со строки `python3 -m venv`. При входе Codex пройдите авторизацию в браузере. На компьютере без браузера проверьте возможность входа через `codex login --device-auth`.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

При ошибке остановитесь. Проверьте, что установлен bubblewrap и политика системы разрешает изолированные пространства имён пользователя. В контейнерах и некоторых корпоративных окружениях они недоступны. Не отключайте системные ограничения ради запуска.

## 3. Установите команду

```sh
./pplx_connector.py install
export PATH="$HOME/.local/bin:$PATH"
pplx-connector status
```

Для новых сеансов добавьте строку `export PATH="$HOME/.local/bin:$PATH"` в `~/.profile` или файл запуска вашей оболочки. Оставьте папку на месте — команда ссылается на неё.

**Хранение ключей.** На рабочем столе Linux нужен разблокированный Secret Service, например GNOME Keyring, и утилита `secret-tool`. Настройки без ключей хранятся в `$XDG_STATE_HOME/pplx-codex` или `~/.local/state/pplx-codex`. В WSL и на сервере без хранилища используйте `pplx-connector start --prompt` при каждом запуске. Модель меняется без доступа к ключам через `pplx-connector setup --no-store --default-model MODEL_ID`.

**Дальше** · [Настройка Cloudflare и Perplexity по шагам](cloudflare.md). Начните с шага 1. Если Worker и доступ уже настроены, переходите к шагу 6 и используйте существующие ключи.
