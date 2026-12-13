# Установка на macOS

[English](macos.en.md) · **Русский** · [README](../README.ru.md)

## 1. Подготовьте компьютер

Понадобятся Git, Python 3.11 или новее, [Node.js LTS с npm](https://nodejs.org/), [Codex CLI](https://learn.chatgpt.com/docs/cli) и [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/). Если установлен Homebrew, для установки cloudflared выполните `brew install cloudflared`. Проверьте версии в приложении «Терминал».

```sh
git --version
python3 --version
node --version
cloudflared --version
codex --version
```

Если Codex ещё не установлен, для проверенной версии выполните `npm install -g @openai/codex@0.177.3`.

## 2. Создайте отдельный профиль и проверьте изоляцию

Если вы уже в папке проекта, начните с `python3 -m venv`. Когда откроется браузер, войдите в аккаунт Codex.

```sh
git clone https://github.com/Egorushka-pomidorushka/perplexity-codex-connector.git
cd perplexity-codex-connector
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

Проверка должна завершиться сообщением «Проверка изоляции Codex пройдена». При ошибке `sandbox_apply` повторите проверку в обычном Терминале macOS. Запуск из другой песочницы может блокировать проверку. [Разрешения Codex](https://learn.chatgpt.com/docs/permissions)

## 3. Установите команду

```sh
./pplx_connector.py install
export PATH="$HOME/.local/bin:$PATH"
pplx-connector status
```

Для новых окон добавьте `export PATH="$HOME/.local/bin:$PATH"` в `~/.zshrc`, если утилита об этом попросит. Не перемещайте проект после установки. Ключи хранятся в Связке ключей macOS. Команда совместима с прежними `.venv` и `codex-home` в `~/pplx-codex-bridge`. При наличии обоих вариантов приоритет у папки `bridge/`.

**Дальше** · [Настройка Cloudflare и Perplexity по шагам](cloudflare.md). Начните с шага 1. Если Worker и доступ уже настроены, переходите к шагу 6 и используйте существующие ключи.
