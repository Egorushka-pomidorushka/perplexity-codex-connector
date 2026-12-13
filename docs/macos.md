# Развёртывание на macOS

[English](macos.en.md) · **Русский** · [README](../README.ru.md)

Для новой установки нужны Python 3.11 или новее, Node.js для Wrangler, Codex CLI и `cloudflared`. Каждый пользователь разворачивает собственные Worker, туннель, VPC Service и сервисный токен Access. Покупать домен для `workers.dev` не нужно.

Проверенные версии на Mac — Codex CLI `0.177.3`, `cloudflared` `2026.12.0` и Python `3.15.2`.

## 1. Подготовьте Codex

Из корня проекта установите зависимости и авторизуйте отдельный профиль. Вход в ChatGPT в профиле хранится на вашем Mac. [Установка Codex CLI](https://learn.chatgpt.com/docs/cli)

```zsh
python3 -m venv bridge/.venv
bridge/.venv/bin/python -m pip install -r bridge/requirements.txt
CODEX_HOME="$PWD/bridge/codex-home" codex login
bridge/.venv/bin/python -B bridge/pplx_codex_text_bridge.py \
  --codex-home "$PWD/bridge/codex-home" --check-sandbox
```

Проверка изоляции запускается до открытия MCP на `8790`. Если она не проходит, используйте обычный локальный Терминал Mac и проверьте поддержку профилей разрешений установленной версией Codex. [Разрешения Codex](https://learn.chatgpt.com/docs/permissions)

Если вы продолжаете предыдущий пилот с виртуальным окружением и входом в `~/pplx-codex-bridge`, утилита умеет использовать существующие `.venv` и `codex-home` оттуда.

## 2. Подготовьте своё подключение Cloudflare

1. В Cloudflare создайте удалённо управляемый Tunnel. Токен этого туннеля понадобится при `setup`. Туннель должен подключаться по QUIC. Разрешите исходящий UDP `7844` к узлам Cloudflare. [Требования к туннелю](https://developers.cloudflare.com/workers-vpc/configuration/tunnel/)
2. Создайте HTTP VPC Service с этим туннелем и адресом `127.0.0.1:8790`. Скопируйте идентификатор сервиса в свой `worker/wrangler.toml`. [Создание VPC Service](https://developers.cloudflare.com/workers-vpc/configuration/vpc-services/)

   ```zsh
   cp worker/wrangler.toml.example worker/wrangler.toml
   ```

   Выберите свободное имя Worker в своём аккаунте, чтобы не перезаписать существующее развёртывание. Замените `service_id` на ваш VPC Service ID. Worker сохраняет `Authorization` и заголовки MCP при проксировании. Скопируйте адрес `workers.dev` из вывода деплоя и добавьте `/mcp`.

   ```zsh
   (cd worker && npx wrangler login && npx wrangler deploy)
   ```

3. Включите Cloudflare Access для production URL этого Worker. Добавьте политику **Service Auth** и включите в неё конкретный сервисный токен Perplexity. Скопируйте его **Client ID и Client Secret** для формы Perplexity. До запуска туннеля убедитесь, что Access отклоняет запросы без сервисного токена. [Access для Worker](https://developers.cloudflare.com/workers/configuration/cloudflare-access/) · [Сервисные токены](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)
4. Создайте отдельный `PILOT_TOKEN` из 64 строчных шестнадцатеричных символов. На macOS можно отправить случайное значение прямо в буфер обмена:

   ```zsh
   openssl rand -hex 32 | tr -d '\n' | pbcopy
   ```

   Это API Key локального MCP. Сохраните его в менеджере паролей или сразу используйте в обоих местах, затем очистите буфер обмена. Токен туннеля вводится только для `cloudflared`. Client ID и Client Secret используются только в настройках Perplexity.

## 3. Запустите коннектор

Из корня проекта один раз выполните `./pplx_connector.py install`. Далее команда `pplx-connector` доступна из любой папки. Если установщик попросит добавить `~/.local/bin` в `PATH`, добавьте указанную строку в `~/.zshrc` и откройте новое окно Терминала.

При первой настройке введите токен туннеля и API Key MCP в скрытые запросы утилиты. Она проверит, что ключи записаны целиком.

```zsh
pplx-connector setup --default-model gpt-6.2-sol --default-reasoning medium
pplx-connector start
```

Утилита запускает оба процесса по команде `start`. Проверить готовность можно через `pplx-connector status`, выключить через `pplx-connector stop`. Для переиспользования уже настроенного Worker достаточно существующего URL и его текущих ключей.

## 4. Подключите Perplexity

В **Plugins → Add custom → Add MCP connector → Remote** укажите свой HTTPS URL с путём `/mcp` и настройте **Streamable HTTP**, **Authentication → API Key** с `PILOT_TOKEN` и **Network access → Cloudflare Access** со своей парой Client ID и Client Secret. Запрос без Access-токена должен получить отказ `403`, локальный MCP без `PILOT_TOKEN` отвечает `401`. [Настройка remote MCP](https://www.perplexity.ai/help-center/en/articles/13915507-adding-custom-remote-connectors)

Проведите сквозную проверку в обычном чате с [синтетическим примером из README](../README.ru.md). После ротации туннеля используйте `setup --replace-tunnel-token`. Для замены обоих локальных ключей используйте `setup --replace-keys` и обновите поле API Key Perplexity при изменении `PILOT_TOKEN`.
